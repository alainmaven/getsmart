import json
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from pydantic import ValidationError

from . import llm, prompts
from .brief import BRIEF_TOOL_NAME, TOOL_CONFIG, ResearchBrief
from .models import Conversation, Message

LOCK_TTL = timedelta(minutes=5)
MAX_TOOL_ROUNDS = 2
READY_ACK = "I have enough to start. Review the brief, then start the research or add more detail."
GAVE_UP = "I couldn't put the brief together yet. Could you tell me a bit more about what you need?"


class ConversationBusy(Exception):
    pass


# ── Locking ────────────────────────────────────────────────────────────────


def start_turn(conversation):
    now = timezone.now()
    acquired = Conversation.objects.filter(
        Q(generating_since__isnull=True) | Q(generating_since__lt=now - LOCK_TTL),
        pk=conversation.pk,
        # READY is allowed so the user can "add more" after a brief was submitted.
        status__in=[Conversation.Status.CLARIFYING, Conversation.Status.READY],
    ).update(generating_since=now)
    if not acquired:
        raise ConversationBusy()


def _end_turn(conversation):
    Conversation.objects.filter(pk=conversation.pk).update(
        generating_since=None, updated_at=timezone.now()
    )


# ── Streaming one model round ──────────────────────────────────────────────


def _stream_round(messages, blocks):
    """Sub-generator: yields client events, RETURNS (content, stop_reason, usage).

    `blocks` is filled in place so the caller can recover partial text if the
    stream is interrupted (an interrupted generator never reaches its return).
    """
    stop_reason, usage = "interrupted", {}
    for event in llm.converse_stream(
        messages, system=prompts.CLARIFY_SYSTEM, tool_config=TOOL_CONFIG
    ):
        if "contentBlockStart" in event:
            start = event["contentBlockStart"]
            tool = start["start"].get("toolUse")
            if tool:
                blocks[start["contentBlockIndex"]] = {"toolUse": tool, "input": []}
                yield {"type": "status", "status": "drafting_brief"}
        elif "contentBlockDelta" in event:
            idx = event["contentBlockDelta"]["contentBlockIndex"]
            delta = event["contentBlockDelta"]["delta"]
            if "text" in delta:
                blocks.setdefault(idx, {"text": []})["text"].append(delta["text"])
                yield {"type": "delta", "text": delta["text"]}
            elif "toolUse" in delta:
                blocks[idx]["input"].append(delta["toolUse"]["input"])
        elif "messageStop" in event:
            stop_reason = event["messageStop"]["stopReason"]
        elif "metadata" in event:
            usage = event["metadata"].get("usage", {})
    return _to_content(blocks), stop_reason, usage


def _to_content(blocks):
    """Rebuild ordered Converse ContentBlocks from streamed fragments."""
    content = []
    for idx in sorted(blocks):
        block = blocks[idx]
        if "text" in block:
            text = "".join(block["text"])
            if text:
                content.append({"text": text})
        else:
            # Tool input streams as fragments of a JSON string; only the whole is parseable.
            try:
                tool_input = json.loads("".join(block["input"]) or "{}")
            except json.JSONDecodeError:
                tool_input = {}
            content.append({"toolUse": {**block["toolUse"], "input": tool_input}})
    return content


# ── Tool handling ──────────────────────────────────────────────────────────


def _tool_result(tool_use_id, text, status):
    return {
        "toolResult": {
            "toolUseId": tool_use_id,
            "content": [{"text": text}],
            "status": status,
        }
    }


def _handle_tool_uses(content):
    """Answer every toolUse in `content`. Returns (user message with toolResults, brief or None)."""
    results, brief = [], None
    for block in content:
        tool_use = block.get("toolUse")
        if not tool_use:
            continue
        if tool_use["name"] != BRIEF_TOOL_NAME:
            results.append(
                _tool_result(
                    tool_use["toolUseId"], f"Unknown tool: {tool_use['name']}", "error"
                )
            )
            continue
        try:
            brief = ResearchBrief.model_validate(tool_use["input"])
            results.append(
                _tool_result(tool_use["toolUseId"], "Brief recorded.", "success")
            )
        except ValidationError as e:
            errors = json.dumps(
                e.errors(include_url=False, include_context=False, include_input=False)
            )
            results.append(
                _tool_result(
                    tool_use["toolUseId"],
                    f"The brief is invalid. Fix these problems and call the tool again: {errors}",
                    "error",
                )
            )
    return {"role": "user", "content": results}, brief


# ── Persistence ────────────────────────────────────────────────────────────


def _wire(msgs):
    """Strip our bookkeeping keys; Bedrock only accepts role + content."""
    return [{"role": m["role"], "content": m["content"]} for m in msgs]


def _save_turn(
    conversation, msgs, *, status=Conversation.Status.CLARIFYING, brief=None
):
    """Write all messages of a turn plus the conversation's new state, all or nothing."""
    updates = {"status": status}
    if brief is not None:
        updates["research_brief"] = brief.model_dump(mode="json")
    with transaction.atomic():
        saved = [
            Message.objects.create(
                conversation=conversation,
                role=m["role"],
                content=m["content"],
                stop_reason=m.get("stop_reason", ""),
                model_id=m.get("model_id", ""),
                input_tokens=m.get("usage", {}).get("inputTokens"),
                output_tokens=m.get("usage", {}).get("outputTokens"),
            )
            for m in msgs
        ]
        Conversation.objects.filter(pk=conversation.pk).update(**updates)
    return saved


# ── Public API ─────────────────────────────────────────────────────────────


def stream_turn(conversation, text):
    """Generator. Caller must have called start_turn(). Yields domain events, not SSE."""
    history = [m.to_converse() for m in conversation.messages.all()]
    new = [{"role": "user", "content": [{"text": text}]}]
    brief, saved, blocks = None, False, {}

    try:
        for _ in range(MAX_TOOL_ROUNDS):
            blocks = {}
            content, stop_reason, usage = yield from _stream_round(
                _wire(history + new), blocks
            )
            new.append(
                {
                    "role": "assistant",
                    "content": content,
                    "stop_reason": stop_reason,
                    "usage": usage,
                    "model_id": settings.BEDROCK_CHAT_MODEL_ID,
                }
            )
            if stop_reason != "tool_use":
                break
            tool_results, brief = _handle_tool_uses(content)
            new.append(tool_results)
            if brief:
                # Server-written close of the turn: no second model call needed.
                new.append(
                    {
                        "role": "assistant",
                        "content": [{"text": READY_ACK}],
                        "stop_reason": "server",
                    }
                )
                break

        if new[-1]["role"] == "user":  # rounds exhausted while still fixing the brief
            new.append(
                {
                    "role": "assistant",
                    "content": [{"text": GAVE_UP}],
                    "stop_reason": "server",
                }
            )

        status = Conversation.Status.READY if brief else Conversation.Status.CLARIFYING
        replies = _save_turn(conversation, new, status=status, brief=brief)
        saved = True

        if brief:
            yield {"type": "brief", "brief": brief.model_dump(mode="json")}
        yield {
            "type": "end",
            "message_id": replies[-1].id,
            "status": status,
            "stop_reason": new[-1]["stop_reason"],
        }
    finally:
        # Interrupted during a plain-text first round: keep what the user saw.
        # Anything involving a tool is all-or-nothing (a toolUse can't be saved without its toolResult).
        if not saved and len(new) == 1:
            partial = "".join(
                "".join(b["text"]) for _, b in sorted(blocks.items()) if "text" in b
            )
            if partial:
                _save_turn(
                    conversation,
                    new
                    + [
                        {
                            "role": "assistant",
                            "content": [{"text": partial}],
                            "stop_reason": "interrupted",
                            "model_id": settings.BEDROCK_CHAT_MODEL_ID,
                        }
                    ],
                )
        _end_turn(conversation)


def send_message(conversation, text):
    """Non-streaming wrapper: runs the same turn to completion. Returns the final 'end' event.

    Raises ConversationBusy if another turn holds the lock.
    """
    start_turn(conversation)
    end = None
    for event in stream_turn(conversation, text):
        if event["type"] == "end":
            end = event
    return end

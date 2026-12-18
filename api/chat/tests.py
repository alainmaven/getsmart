import json
from unittest.mock import patch

from accounts.models import User
from django.test import TestCase, override_settings

from chat import services
from chat.llm import LLMError
from chat.models import Conversation


def text_stream(text):
    """Fake converse_stream events for a plain-text reply, split across two deltas."""
    return [
        {"messageStart": {"role": "assistant"}},
        {"contentBlockDelta": {"delta": {"text": text[:3]}, "contentBlockIndex": 0}},
        {"contentBlockDelta": {"delta": {"text": text[3:]}, "contentBlockIndex": 0}},
        {"contentBlockStop": {"contentBlockIndex": 0}},
        {"messageStop": {"stopReason": "end_turn"}},
        {"metadata": {"usage": {"inputTokens": 10, "outputTokens": 2}}},
    ]


VALID_BRIEF = {
    "title": "Solid-state batteries",
    "objective": "Understand the manufacturing challenges of solid-state batteries.",
    "key_questions": ["What limits production yield?", "What is the cost per kWh?"],
    "audience": "Engineering team, technical",
    "depth": "standard",
}
INVALID_BRIEF = {**VALID_BRIEF, "key_questions": ["Only one question"]}  # schema needs >= 2


def tool_stream(brief, tool_use_id="t1"):
    """Fake events for a reply that says a few words, then calls submit_research_brief.

    The tool input is split mid-JSON across two deltas, like the real stream.
    """
    raw = json.dumps(brief)
    half = len(raw) // 2
    return [
        {"messageStart": {"role": "assistant"}},
        {"contentBlockDelta": {"delta": {"text": "Got it."}, "contentBlockIndex": 0}},
        {"contentBlockStop": {"contentBlockIndex": 0}},
        {
            "contentBlockStart": {
                "start": {"toolUse": {"toolUseId": tool_use_id, "name": "submit_research_brief"}},
                "contentBlockIndex": 1,
            }
        },
        {"contentBlockDelta": {"delta": {"toolUse": {"input": raw[:half]}}, "contentBlockIndex": 1}},
        {"contentBlockDelta": {"delta": {"toolUse": {"input": raw[half:]}}, "contentBlockIndex": 1}},
        {"contentBlockStop": {"contentBlockIndex": 1}},
        {"messageStop": {"stopReason": "tool_use"}},
        {"metadata": {"usage": {"inputTokens": 50, "outputTokens": 40}}},
    ]


def streams(*event_lists):
    """side_effect that returns a fresh fake stream per model call, in order."""
    calls = iter(event_lists)
    return lambda *args, **kwargs: iter(next(calls))


def failing_stream(*args, **kwargs):
    raise LLMError("boom", code="ThrottlingException", retryable=True)
    yield  # unreachable, but makes this a generator, like the real converse_stream


# Safety net: if a test forgets to mock the model, it fails instead of calling real Bedrock.
@override_settings(BEDROCK_CHAT_MODEL_ID="test-model")
@patch("chat.llm.get_client", side_effect=AssertionError("tests must not call Bedrock"))
class SendMessageTests(TestCase):
    def setUp(self):
        self.conv = Conversation.objects.create(
            user=User.objects.create_user("u", password="x")
        )

    @patch("chat.services.llm.converse_stream")
    def test_saves_pair(self, mock_stream, _client):
        mock_stream.return_value = iter(text_stream("Why?"))

        end = services.send_message(self.conv, "hi")

        self.assertEqual(
            list(self.conv.messages.values_list("role", flat=True)),
            ["user", "assistant"],
        )
        reply = self.conv.messages.last()
        self.assertEqual(reply.content, [{"text": "Why?"}])
        self.assertEqual(reply.input_tokens, 10)
        self.assertEqual(end["message_id"], reply.id)

    @patch("chat.services.llm.converse_stream", side_effect=failing_stream)
    def test_failure_persists_nothing(self, _stream, _client):
        with self.assertRaises(LLMError):
            services.send_message(self.conv, "hi")
        self.assertEqual(self.conv.messages.count(), 0)
        self.conv.refresh_from_db()
        self.assertIsNone(self.conv.generating_since)  # lock released on failure


@override_settings(BEDROCK_CHAT_MODEL_ID="test-model")
@patch("chat.llm.get_client", side_effect=AssertionError("tests must not call Bedrock"))
class ResearchBriefTests(TestCase):
    """The step 7 tool loop: brief accepted, self-corrected, or given up on."""

    def setUp(self):
        self.conv = Conversation.objects.create(
            user=User.objects.create_user("u", password="x")
        )

    def run_turn(self, mock_stream):
        services.start_turn(self.conv)
        events = list(services.stream_turn(self.conv, "Here is everything you need"))
        self.conv.refresh_from_db()
        return events

    def roles_and_blocks(self):
        """[(role, first block type), ...] for the stored history."""
        return [(m.role, next(iter(m.content[0]))) for m in self.conv.messages.all()]

    @patch("chat.services.llm.converse_stream")
    def test_valid_brief_marks_ready(self, mock_stream, _client):
        mock_stream.side_effect = streams(tool_stream(VALID_BRIEF))

        events = self.run_turn(mock_stream)

        self.assertEqual(mock_stream.call_count, 1)  # the ack is server-written, not a 2nd call
        self.assertEqual(self.conv.status, Conversation.Status.READY)
        self.assertEqual(self.conv.research_brief["title"], VALID_BRIEF["title"])
        self.assertEqual(
            self.roles_and_blocks(),
            [("user", "text"), ("assistant", "text"), ("user", "toolResult"), ("assistant", "text")],
        )
        # The assistant turn kept both blocks, in order, with the JSON fragments reassembled.
        tool_turn = self.conv.messages.all()[1].content
        self.assertEqual(tool_turn[0], {"text": "Got it."})
        self.assertEqual(tool_turn[1]["toolUse"]["input"], VALID_BRIEF)
        # Every toolUse is answered by a toolResult with the same id.
        result = self.conv.messages.all()[2].content[0]["toolResult"]
        self.assertEqual((result["toolUseId"], result["status"]), ("t1", "success"))
        self.assertEqual([e["type"] for e in events], ["delta", "status", "brief", "end"])
        self.assertIsNone(self.conv.generating_since)

    @patch("chat.services.llm.converse_stream")
    def test_invalid_brief_is_fed_back_and_fixed(self, mock_stream, _client):
        mock_stream.side_effect = streams(
            tool_stream(INVALID_BRIEF, "t1"), tool_stream(VALID_BRIEF, "t2")
        )

        self.run_turn(mock_stream)

        self.assertEqual(mock_stream.call_count, 2)
        # Round 2 was sent the error toolResult, so the model could see what to fix.
        round_two = mock_stream.call_args_list[1].args[0]
        feedback = round_two[-1]["content"][0]["toolResult"]
        self.assertEqual((feedback["toolUseId"], feedback["status"]), ("t1", "error"))
        self.assertIn("key_questions", feedback["content"][0]["text"])

        self.assertEqual(self.conv.status, Conversation.Status.READY)
        self.assertEqual(self.conv.research_brief["key_questions"], VALID_BRIEF["key_questions"])
        self.assertEqual(self.conv.messages.count(), 6)  # user, toolUse, error, toolUse, ok, ack

    @patch("chat.services.llm.converse_stream")
    def test_gives_up_after_max_rounds(self, mock_stream, _client):
        mock_stream.side_effect = streams(
            tool_stream(INVALID_BRIEF, "t1"), tool_stream(INVALID_BRIEF, "t2")
        )

        events = self.run_turn(mock_stream)

        self.assertEqual(mock_stream.call_count, services.MAX_TOOL_ROUNDS)  # bounded: no 3rd call
        self.assertEqual(self.conv.status, Conversation.Status.CLARIFYING)
        self.assertIsNone(self.conv.research_brief)
        last = self.conv.messages.last()
        self.assertEqual((last.role, last.content[0]["text"]), ("assistant", services.GAVE_UP))
        self.assertNotIn("brief", [e["type"] for e in events])

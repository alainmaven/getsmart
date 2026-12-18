import json
import logging

from django.core.serializers.json import DjangoJSONEncoder
from django.http import StreamingHttpResponse
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import APIException
from rest_framework.renderers import BaseRenderer, JSONRenderer
from rest_framework.response import Response

from . import services
from .llm import LLMError
from .models import Conversation
from .serializers import (
    ConversationDetailSerializer,
    ConversationSerializer,
    SendMessageSerializer,
)

logger = logging.getLogger(__name__)


class LLMUnavailable(APIException):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_detail = "The assistant is currently not available. Please try again later."
    default_code = "llm_unavailable"


class LLMFailed(APIException):
    status_code = status.HTTP_502_BAD_GATEWAY
    default_detail = "The assistant could not respond."
    default_code = "llm_failed"


class EventStreamRenderer(BaseRenderer):
    media_type = "text/event-stream"
    format = "sse"

    def render(self, data, accepted_media_type=None, renderer_context=None):
        return (
            json.dumps(data, cls=DjangoJSONEncoder).encode()
            if data is not None
            else b""
        )


def sse(event, data):
    return f"event: {event}\ndata: {json.dumps(data, cls=DjangoJSONEncoder)}\n\n"


def sse_stream(events):
    yield ": open\n\n"
    try:
        for e in events:
            yield sse(e["type"], e)
    except LLMError as e:
        logger.warning(
            "LLM stream failed: code=%s retryable=%s",
            e.code,
            e.retryable,
            exc_info=True,
        )
        yield sse(
            "error",
            {
                "type": "error",
                "code": "llm_unavailable" if e.retryable else "llm_failed",
                "retryable": e.retryable,
            },
        )


class ConversationViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    throttle_scope = None

    def get_queryset(self):
        qs = Conversation.objects.filter(user=self.request.user)
        if self.action == "retrieve":
            qs = qs.prefetch_related("messages")
        return qs

    def get_serializer_class(self):
        if self.action == "retrieve":
            return ConversationDetailSerializer
        if self.action in ("messages", "stream"):
            return SendMessageSerializer
        return ConversationSerializer

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

    @action(detail=True, methods=["post"], throttle_scope="chat_send")
    def messages(self, request, pk=None):
        conversation = self.get_object()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        # The status/busy check lives in services.start_turn (atomic), not here.
        try:
            services.send_message(conversation, serializer.validated_data["text"])
        except services.ConversationBusy:
            return Response(
                {"detail": "Conversation is busy or no longer accepting messages."},
                status=status.HTTP_409_CONFLICT,
            )
        except LLMError as e:
            logger.warning(
                "LLM call failed: code=%s retryable=%s",
                e.code,
                e.retryable,
                exc_info=True,
            )
            raise LLMUnavailable() if e.retryable else LLMFailed()

        # Return the whole conversation: the reply may have produced a brief and a status change.
        conversation.refresh_from_db()
        return Response(
            ConversationDetailSerializer(conversation).data,
            status=status.HTTP_201_CREATED,
        )

    @action(
        detail=True,
        methods=["post"],
        throttle_scope="chat_send",
        renderer_classes=[JSONRenderer, EventStreamRenderer],
    )
    def stream(self, request, pk=None):
        conversation = self.get_object()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            services.start_turn(conversation)
        except services.ConversationBusy:
            return Response(
                {"detail": "Conversation is busy or no longer accepting messages"},
                status=status.HTTP_409_CONFLICT,
            )
        events = services.stream_turn(conversation, serializer.validated_data["text"])
        response = StreamingHttpResponse(
            sse_stream(events), content_type="text/event-strem"
        )
        response["Cache-control"] = "no-cache"
        response["X-Accel-Buffering"] = "no"
        return response

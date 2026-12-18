import logging

from chat.brief import ResearchBrief
from chat.models import Conversation
from django.db import transaction
from django.utils import timezone

from .models import ResearchRun

logger = logging.getLogger(__name__)
BRIEF_SCHEMA_VERSION = 1


class NotReady(Exception):
    pass


def start_research(conversation) -> ResearchRun:
    with transaction.atomic():
        claimed = Conversation.objects.filter(
            pk=conversation.pk,
            status=Conversation.Status.READY,
            generating_since__isnull=True,
        ).update(status=Conversation.Status.SUBMITTED, updated_at=timezone.now())
        if not claimed:
            raise NotReady()

        conversation.refresh_from_db(fields=["research_brief"])
        brief = ResearchBrief.model_validate(conversation.research_brief)

        run = ResearchRun.objects.create(
            conversation=conversation,
            user=conversation.user,
            brief=brief.model_dump(mode="json"),
            brief_schema_version=BRIEF_SCHEMA_VERSION,
        )
        transaction.on_commit(lambda: enqueue_run(run.id))
    return run


def enqueue_run(run_id):
    """Phase 2 seam: hand the run to whatever executes research."""
    logger.info("Research run %s queued (no executor yet)", run_id)

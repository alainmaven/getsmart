from unittest.mock import patch

from accounts.models import User
from chat.models import Conversation
from rest_framework.test import APITestCase

from research.models import ResearchRun

BRIEF = {
    "title": "Solid-state batteries",
    "objective": "Understand the manufacturing challenges of solid-state batteries.",
    "key_questions": ["What limits yield?", "What is the cost per kWh?"],
    "audience": "Engineering team",
    "depth": "standard",
}


class StartResearchTests(APITestCase):
    def setUp(self):
        self.me = User.objects.create_user("me", password="x")
        self.client.force_authenticate(self.me)
        self.conv = Conversation.objects.create(
            user=self.me, status=Conversation.Status.READY, research_brief=BRIEF
        )

    def start(self, conv=None):
        return self.client.post(
            "/api/research-runs/",
            {"conversation": str((conv or self.conv).id)},
            format="json",
        )

    @patch("research.services.enqueue_run")
    def test_ready_conversation_starts_run(self, enqueue):
        with self.captureOnCommitCallbacks(execute=True):
            res = self.start()

        self.assertEqual(res.status_code, 202)
        self.assertIn(f"/api/research-runs/{res.data['id']}/", res["Location"])
        run = ResearchRun.objects.get()
        self.assertEqual((run.status, run.brief["title"]), ("queued", BRIEF["title"]))
        self.conv.refresh_from_db()
        self.assertEqual(self.conv.status, Conversation.Status.SUBMITTED)
        enqueue.assert_called_once_with(run.id)

    @patch("research.services.enqueue_run")
    def test_second_start_is_rejected(self, enqueue):
        with self.captureOnCommitCallbacks(execute=True):
            self.start()
            res = self.start()
        self.assertEqual(res.status_code, 409)
        self.assertEqual(ResearchRun.objects.count(), 1)
        enqueue.assert_called_once()

    @patch("research.services.enqueue_run")
    def test_not_ready_is_rejected(self, enqueue):
        Conversation.objects.filter(pk=self.conv.pk).update(
            status=Conversation.Status.CLARIFYING
        )
        self.assertEqual(self.start().status_code, 409)
        self.assertFalse(ResearchRun.objects.exists())
        enqueue.assert_not_called()

    def test_cannot_start_someone_elses(self):
        other = User.objects.create_user("other", password="x")
        theirs = Conversation.objects.create(
            user=other, status=Conversation.Status.READY, research_brief=BRIEF
        )
        self.assertEqual(self.start(theirs).status_code, 404)

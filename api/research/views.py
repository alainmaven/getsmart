from chat.models import Conversation
from django.shortcuts import get_object_or_404
from rest_framework import mixins, status, viewsets
from rest_framework.response import Response
from rest_framework.reverse import reverse

from . import services
from .models import ResearchRun
from .serializers import ResearchRunSerializer, StartResearchSerializer


class ResearchRunViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    throttle_scope = None

    def get_queryset(self):
        return ResearchRun.objects.filter(user=self.request.user)

    def get_serializer_class(self):
        return (
            StartResearchSerializer
            if self.action == "create"
            else ResearchRunSerializer
        )

    def get_throttles(self):
        self.throttle_scope = "research_start" if self.action == "create" else None
        return super().get_throttles()

    def create(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        conversation = get_object_or_404(
            Conversation,
            pk=serializer.validated_data["conversation"],
            user=request.user,
        )

        try:
            run = services.start_research(conversation)
        except services.NotReady:
            return Response(
                {"detail": "Conversation is not ready for research."},
                status=status.HTTP_409_CONFLICT,
            )

        location = reverse("research-run-detail", args=[run.id], request=request)
        return Response(
            ResearchRunSerializer(run).data,
            status=status.HTTP_202_ACCEPTED,
            headers={"Location": location},
        )

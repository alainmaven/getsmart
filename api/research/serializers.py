from rest_framework import serializers

from .models import ResearchRun


class StartResearchSerializer(serializers.Serializer):
    conversation = serializers.UUIDField()


class ResearchRunSerializer(serializers.ModelSerializer):
    class Meta:
        model = ResearchRun
        fields = [
            "id",
            "conversation",
            "status",
            "brief",
            "created_at",
            "started_at",
            "finished_at",
        ]
        read_only_fields = fields

from django.contrib import admin

from .models import ResearchRun


@admin.register(ResearchRun)
class ResearchRunAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "conversation", "status", "created_at")
    list_filter = ("status",)
    readonly_fields = (
        "id",
        "conversation",
        "user",
        "brief",
        "brief_schema_version",
        "execution_ref",
        "created_at",
        "started_at",
        "finished_at",
        "updated_at",
    )

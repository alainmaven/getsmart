from django.contrib import admin

from .models import Conversation, Message


class MessageInline(admin.TabularInline):
    model = Message
    extra = 0
    fields = (
        "role",
        "content",
        "stop_reason",
        "input_tokens",
        "output_tokens",
        "created_at",
    )
    readonly_fields = ("created_at",)


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "title", "status", "updated_at")
    list_filter = ("status",)
    search_fields = ("title", "user__email", "user__username")
    readonly_fields = ("id", "created_at", "updated_at")
    inlines = [MessageInline]


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ("id", "conversation", "role", "stop_reason", "created_at")
    list_filter = ("role",)

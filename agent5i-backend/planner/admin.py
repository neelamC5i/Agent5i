from django.contrib import admin

from .models import (
    Conversation,
    Dashboard,
    EmbeddingJob,
    ImplementationPattern,
    ManualProcessVersion,
    ParseJob,
    PromptSuggestion,
    UploadedDocument,
    UploadSession,
)


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "title", "domain", "is_active", "created_at")
    list_filter = ("is_active", "domain")
    search_fields = ("title", "user__username")
    readonly_fields = ("id", "created_at", "updated_at")


@admin.register(ManualProcessVersion)
class ManualProcessVersionAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "chart_id", "process_type", "domain", "user", "created_at")
    list_filter = ("process_type", "domain", "immutable")
    search_fields = ("name", "chart_id", "user__username")
    readonly_fields = ("id", "created_at", "updated_at")


@admin.register(Dashboard)
class DashboardAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "user", "brand", "country", "department")
    search_fields = ("name", "user__username")


@admin.register(PromptSuggestion)
class PromptSuggestionAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "user", "domain", "is_active", "created_at")
    list_filter = ("is_active", "domain")
    search_fields = ("title", "user__username")


@admin.register(UploadSession)
class UploadSessionAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "status", "domain", "created_at")
    list_filter = ("status", "domain")
    search_fields = ("user__username",)


@admin.register(UploadedDocument)
class UploadedDocumentAdmin(admin.ModelAdmin):
    list_display = ("id", "filename", "doc_type", "status", "session", "created_at")
    list_filter = ("status", "doc_type")
    search_fields = ("filename",)


@admin.register(EmbeddingJob)
class EmbeddingJobAdmin(admin.ModelAdmin):
    list_display = ("id", "session", "status", "attempts", "created_at")
    list_filter = ("status",)


@admin.register(ParseJob)
class ParseJobAdmin(admin.ModelAdmin):
    list_display = ("id", "document", "status", "attempts", "created_at")
    list_filter = ("status",)


@admin.register(ImplementationPattern)
class ImplementationPatternAdmin(admin.ModelAdmin):
    list_display = ("id", "domain", "pattern_type", "success_rate", "times_used")
    list_filter = ("domain", "pattern_type", "is_template")

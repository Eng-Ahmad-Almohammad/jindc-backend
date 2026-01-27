"""Admin configuration for FAQ."""

from django.contrib import admin

from cms.faq.models import FAQ


@admin.register(FAQ)
class FAQAdmin(admin.ModelAdmin):
    """Admin interface for FAQ."""

    list_display = [
        "id",
        "question_ar",
        "question_en",
        "created_at",
        "updated_at",
    ]
    list_filter = [
        "created_at",
        "updated_at",
    ]
    search_fields = [
        "question_ar",
        "question_en",
        "answer_ar",
        "answer_en",
    ]
    readonly_fields = [
        "id",
        "created_at",
        "updated_at",
    ]
    fields = [
        "id",
        "question_ar",
        "question_en",
        "answer_ar",
        "answer_en",
        "created_at",
        "updated_at",
    ]

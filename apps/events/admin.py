"""Admin for volunteer days: look up a day, who joined, and cancel one that should not run."""

from django.contrib import admin

from .models import Event, SignUp


class SignUpInline(admin.TabularInline):
    model = SignUp
    extra = 0
    raw_id_fields = ["user"]


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ["title", "org", "starts_at", "status", "capacity"]
    list_filter = ["status", "org__kind", "country"]
    search_fields = ["title", "org__name", "venue_name"]
    raw_id_fields = ["org", "created_by"]
    inlines = [SignUpInline]

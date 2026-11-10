"""Staff view of the contact messages: newest first, a tick for answered, nobody adds one by hand."""

from django.contrib import admin

from .models import ContactMessage


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ("created_at", "name", "email", "language", "answered")
    list_filter = ("answered", "language")
    search_fields = ("name", "email", "message")
    readonly_fields = ("name", "email", "message", "language", "created_at")
    fields = ("created_at", "name", "email", "language", "message", "answered")

    def has_add_permission(self, request):
        return False

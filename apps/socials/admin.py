"""Staff tools for socials (slice SO3): the socials themselves, read only (a business, a day, a place and time, the size limit and the state). A member's replies are private (item 363): they are not in the admin at all, because Settings > Privacy tells members that our team does not see what they keep for themselves."""

from django.contrib import admin

from .models import Social


@admin.register(Social)
class SocialAdmin(admin.ModelAdmin):
    list_display = ("starts_at", "org", "event", "state", "capacity", "alcohol")
    list_filter = ("state", "alcohol")
    list_select_related = ("org", "event")

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def get_readonly_fields(self, request, obj=None):
        return [field.name for field in self.model._meta.fields]

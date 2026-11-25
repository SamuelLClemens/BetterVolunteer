"""Admin for Get help (slice NP3): staff read every listed service, hide one that should not show (a wrong or harmful listing) and add a row copied from a nonprofit's public sources, which needs the address of the source and shows under its own line. A nonprofit's team edits its own rows on its own pages."""

from django.contrib import admin

from .models import HelpService


@admin.register(HelpService)
class HelpServiceAdmin(admin.ModelAdmin):
    """Hiding keeps the row: the public sees nothing, the nonprofit's team still sees it marked as hidden."""

    list_display = ("name", "org", "need", "source", "hidden", "updated_at")
    list_filter = ("hidden", "source", "need", "org__country")
    list_select_related = ("org",)
    raw_id_fields = ("org",)
    search_fields = ("name", "org__name")
    readonly_fields = ("created_at", "updated_at")
    actions = ["hide", "show"]

    @admin.action(description="Hide the selected services from the public")
    def hide(self, request, queryset):
        done = queryset.update(hidden=True)
        self.message_user(request, f"Hidden: {done}")

    @admin.action(description="Show the selected services again")
    def show(self, request, queryset):
        done = queryset.update(hidden=False)
        self.message_user(request, f"Shown: {done}")

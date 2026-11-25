"""Staff's view of crews (slice SO1): crews, their members and days, and the held places. An invitation secret and a buddy link's secret are never shown."""

from django.contrib import admin

from .models import Crew, CrewDay, CrewMember, Hold


class MemberRows(admin.TabularInline):
    model = CrewMember
    extra = 0
    raw_id_fields = ("user",)


@admin.register(Crew)
class CrewAdmin(admin.ModelAdmin):
    list_display = ("name", "created_by", "created_at")
    search_fields = ("name",)
    exclude = ("invite_token",)
    raw_id_fields = ("created_by",)
    inlines = [MemberRows]


@admin.register(CrewDay)
class CrewDayAdmin(admin.ModelAdmin):
    list_display = ("crew", "event", "signed_by", "created_at")
    raw_id_fields = ("crew", "event", "signed_by")


@admin.register(Hold)
class HoldAdmin(admin.ModelAdmin):
    list_display = ("kind", "event", "user", "sharer", "state", "expires_at")
    list_filter = ("kind", "state")
    exclude = ("token",)
    raw_id_fields = ("event", "user", "sharer", "crew_day")

"""Staff tools for report and hide (E3a). Reports: the open ones first, with the item, the reason, how many reports it has and who reported; a one-click Hide and a "reviewed, no action" mark. Hide lines: the add-only history, and a form to hide or show a profile (by handle) or an image (by number). Nothing here edits or deletes a record."""

from django import forms
from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from django.db.models import Count, OuterRef, Subquery
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404
from django.urls import path, reverse
from django.utils.html import format_html

from apps.media.models import Image
from apps.profiles.models import Profile

from . import adminviews, config, hide
from .models import PROFILE, HideLine, Report, Resolution


def item_words(row):
    """Which item a report or a hide line is about, in words staff can look up (a profile's public handle, an image's number)."""
    if row.profile_id:
        return f"Profile {row.profile.handle}"
    if row.image_id:
        return f"Image {row.image_id} ({row.image.kind})"
    return f"{row.get_kind_display()} of a deleted account"


class StatusFilter(admin.SimpleListFilter):
    title = "status"
    parameter_name = "status"

    def lookups(self, request, model_admin):
        return [
            ("open", "Open"),
            (Resolution.HIDDEN, "Item hidden"),
            (Resolution.NO_ACTION, "Reviewed, no action"),
            ("all", "All"),
        ]

    def choices(self, changelist):
        current = self.value() or "open"  # the open ones are what staff come for
        for key, words in self.lookup_choices:
            query = changelist.get_query_string({self.parameter_name: key})
            yield {"selected": current == key, "query_string": query, "display": words}

    def queryset(self, request, queryset):
        value = self.value() or "open"
        if value == "open":
            return queryset.filter(resolution__isnull=True)
        return queryset if value == "all" else queryset.filter(resolution__outcome=value)


@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    list_display = ["created_at", "item", "reason_words", "reports_on_item", "status", "who"]
    list_filter = [StatusFilter, "kind"]
    list_select_related = ["reporter", "profile", "image", "resolution"]
    actions = ["hide_items", "reviewed_no_action"]
    fields = ["kind", "item", "picture", "reason_words", "note", "who", "created_at", "status"]
    readonly_fields = fields

    def get_queryset(self, request):
        same_profile = Report.objects.filter(profile=OuterRef("profile")).values("profile")
        same_image = Report.objects.filter(image=OuterRef("image")).values("image")
        return (
            super()
            .get_queryset(request)
            .annotate(
                on_item=Coalesce(
                    Subquery(same_profile.annotate(n=Count("pk")).values("n")),
                    Subquery(same_image.annotate(n=Count("pk")).values("n")),
                    1,
                )
            )
        )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False  # a report is read, never edited

    def has_delete_permission(self, request, obj=None):
        return False

    def has_hide_permission(self, request):
        return request.user.has_perm("safety.add_hideline")

    @admin.display(description="Item")
    def item(self, obj):
        return item_words(obj)

    @admin.display(description="Reason")
    def reason_words(self, obj):
        return config.label(obj.reason)

    @admin.display(description="Reported by")
    def who(self, obj):
        return obj.reporter.email if obj.reporter_id else "(account deleted)"

    @admin.display(description="Reports on this item", ordering="on_item")
    def reports_on_item(self, obj):
        return obj.on_item

    @admin.display(description="Status")
    def status(self, obj):
        done = getattr(obj, "resolution", None)
        if done is None:
            return "Open"
        return f"{done.get_outcome_display()} ({done.at:%Y-%m-%d %H:%M})"

    @admin.display(description="Picture")
    def picture(self, obj):
        if not (obj.image_id and obj.image.key and obj.image.removed is None):
            return "No picture"
        url = reverse("admin:safety_report_image", args=[obj.pk])
        return format_html('<img src="{}" alt="Reported image" width="320">', url)

    def get_urls(self):
        mine = [
            path(
                "<int:pk>/image/",
                self.admin_site.admin_view(self.image),
                name="safety_report_image",
            )
        ]
        return mine + super().get_urls()

    def image(self, request, pk):
        report = get_object_or_404(Report.objects.select_related("image"), pk=pk)
        if not self.has_view_permission(request):
            raise PermissionDenied
        return adminviews.image_response(report.image)

    @admin.action(
        description="Hide the item of each selected report (reason as reported)",
        permissions=["hide"],
    )
    def hide_items(self, request, queryset):
        done, seen = 0, set()
        for report in queryset.select_related("profile", "image"):
            item = report.profile or report.image
            if item is None or (report.kind, item.pk) in seen:
                continue
            seen.add((report.kind, item.pk))
            if hide.is_hidden(item):  # already hidden: only settle its reports
                hide.settle(
                    Report.objects.filter(**{report.kind: item}), Resolution.HIDDEN, request.user
                )
            else:
                hide.set_hidden(item, True, report.reason, request.user)
            done += 1
        self.message_user(
            request, f"{done} item(s) hidden; their open reports are settled.", messages.SUCCESS
        )

    @admin.action(description="Mark the selected reports reviewed, no action", permissions=["hide"])
    def reviewed_no_action(self, request, queryset):
        count = hide.settle(queryset, Resolution.NO_ACTION, request.user)
        self.message_user(
            request, f"{count} open report(s) marked reviewed, no action.", messages.SUCCESS
        )


class HideForm(forms.ModelForm):
    """Hide or show one item: the kind, its handle or number, a reason from the fixed list and an optional note."""

    target = forms.CharField(label="Profile handle, or image number", max_length=40)
    action = forms.ChoiceField(label="Do", choices=[("hide", "Hide it"), ("show", "Show it again")])
    reason = forms.ChoiceField(label="Reason")

    class Meta:
        model = HideLine
        fields = ["kind", "target", "action", "reason", "note"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        settings = config.settings()
        self.fields["reason"].choices = [
            ("Hide because", list(settings.reasons.items())),
            ("Show again because", list(settings.restore_reasons.items())),
        ]
        if "note" in self.fields:  # the read-only view of an old line has none
            self.fields["note"].widget = forms.Textarea(attrs={"rows": 2})
            self.fields[
                "note"
            ].help_text = "Staff only: never shown to the owner or sent in a notice."

    def clean(self):
        data = super().clean()
        kind, target, action = (
            data.get("kind"),
            (data.get("target") or "").strip(),
            data.get("action"),
        )
        if not (kind and target and action):
            return data
        hiding = action == "hide"
        allowed = config.settings().reasons if hiding else config.settings().restore_reasons
        if data.get("reason") not in allowed:
            self.add_error(
                "reason", "Choose a reason from the group that matches what you are doing."
            )
        if kind == PROFILE:
            self.item = Profile.objects.filter(handle=target.lower()).first()
        else:
            self.item = Image.objects.filter(
                pk=int(target) if target.isdigit() else 0, removed__isnull=True
            ).first()
        if self.item is None:
            self.add_error("target", "No such profile or image.")
        return data


class NowFilter(admin.SimpleListFilter):
    title = "now"
    parameter_name = "now"

    def lookups(self, request, model_admin):
        return [("hidden", "Hidden now"), ("shown", "Shown now (was hidden)")]

    def queryset(self, request, queryset):
        if self.value() in ("hidden", "shown"):
            newest = queryset.filter(pk__in=hide.newest_line_ids())
            return newest.filter(to_hidden=self.value() == "hidden")
        return queryset


@admin.register(HideLine)
class HideLineAdmin(admin.ModelAdmin):
    list_display = ["at", "item", "change", "reason_words", "by"]
    list_filter = [NowFilter, "kind"]
    list_select_related = ["by", "profile", "image"]
    form = HideForm
    shown = ["kind", "item", "from_hidden", "to_hidden", "reason_words", "note", "by", "at"]

    def get_fields(self, request, obj=None):
        return self.shown if obj else ["kind", "target", "action", "reason", "note"]

    def get_readonly_fields(self, request, obj=None):
        return self.shown if obj else []

    def has_change_permission(self, request, obj=None):
        return False  # the history is add-only

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.display(description="Item")
    def item(self, obj):
        return item_words(obj)

    @admin.display(description="Change")
    def change(self, obj):
        return "Hidden" if obj.to_hidden else "Shown again"

    @admin.display(description="Reason")
    def reason_words(self, obj):
        return config.label(obj.reason)

    def save_model(self, request, obj, form, change):
        """Add the line through the one rule, then let the admin log it as this new row."""
        line = hide.set_hidden(
            form.item,
            form.cleaned_data["action"] == "hide",
            form.cleaned_data["reason"],
            request.user,
            form.cleaned_data["note"],
        )
        obj.__dict__.update({k: v for k, v in vars(line).items() if k != "_state"})
        obj._state.adding = False


from . import limitadmin  # noqa: E402,F401  (registers the posting limits page)

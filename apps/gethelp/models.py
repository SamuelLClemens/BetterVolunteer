"""The services a nonprofit lists (slice NP3): what it offers, who may use it, the languages, the accessibility and how to reach it. A row is the nonprofit's own words or, when staff copy them, taken from its public sources; Better Volunteer checks none of it."""

from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _

from . import config

SOURCES = [
    ("nonprofit", _("Listed by the nonprofit")),
    ("public", _("From its public sources")),
]


class HelpService(models.Model):
    """One service of one nonprofit. The need, the languages and the accessibility are keys of data/gethelp.json (a list in a file, not in the database, so adding one is an edit and never a migration)."""

    org = models.ForeignKey(
        "orgs.Organization", on_delete=models.CASCADE, related_name="help_services"
    )
    need = models.CharField(max_length=20)
    name = models.CharField(max_length=80)
    summary = models.CharField(max_length=300)
    eligibility = models.CharField(max_length=300, blank=True)
    languages = models.JSONField(default=list, blank=True)
    access = models.JSONField(default=list, blank=True)
    phone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    website = models.URLField(blank=True)
    how_to_reach = models.CharField(max_length=300, blank=True)
    source = models.CharField(max_length=10, choices=SOURCES, default="nonprofit")
    source_url = models.URLField(
        blank=True
    )  # where staff read a "public" row; empty for the nonprofit's own words
    hidden = models.BooleanField(
        default=False
    )  # staff hid it: the public sees nothing, the team still sees the row marked
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(
        auto_now=True
    )  # "last updated" on the listing; staff hide and show use update(), which leaves it alone

    class Meta:
        ordering = ["need", "name"]
        constraints = [
            models.UniqueConstraint(fields=["org", "name"], name="gethelp_one_name_per_org"),
            models.CheckConstraint(
                condition=models.Q(source="nonprofit") | ~models.Q(source_url=""),
                name="gethelp_public_row_has_source",
            ),
        ]
        indexes = [models.Index(fields=["need"], name="gethelp_need_idx")]

    def __str__(self):
        return f"{self.name} ({self.org})"

    def clean(self):
        """What the admin form checks before staff save a row: the lists' keys and the source of a copied row."""
        current = config.settings()
        errors = {}
        self.languages = (
            [] if self.languages is None else self.languages
        )  # a cleared box in the admin
        self.access = [] if self.access is None else self.access
        if self.need and current.need(self.need) is None:
            errors["need"] = _("Use a need from the list in data/gethelp.json.")
        for field, find, message in (
            ("languages", current.language, _("Use only the language keys of data/gethelp.json.")),
            (
                "access",
                current.access_mark,
                _("Use only the accessibility keys of data/gethelp.json."),
            ),
        ):
            keys = getattr(self, field)
            if not isinstance(keys, list) or any(
                not isinstance(key, str) or find(key) is None for key in keys
            ):
                errors[field] = message
        if self.source == "public" and not self.source_url:
            errors["source_url"] = _("Add the address of the public source.")
        if errors:
            raise ValidationError(errors)

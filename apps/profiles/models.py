"""A member's profile settings: a random public handle, who may see the page (C10: private until the member chooses otherwise, which every section follows) and the audience of each section that has one of its own (PV1). The numbers on the page are computed from verified hours, never stored."""

from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.audience.models import ONLY_ME, PUBLIC, Shared

PRIVATE = "private"  # C10's word for Only me; PUBLIC is the same word in C10 and in apps.audience
VISIBILITIES = [
    (PRIVATE, _("Only me")),
    (PUBLIC, _("Anyone with the link")),
]

# The parts of a profile page, each with an audience (apps/profiles/sections.py decides who sees which).
SECTIONS = [
    ("name", _("Name")),
    ("photo", _("Photo")),
    ("banner", _("Banner")),
    ("level", _("Level and thermometer")),
    ("stats", _("Contributions")),
    ("badges", _("Badges")),
    ("skills", _("Skills")),
    ("endorsements", _("Endorsements")),
]


class Profile(models.Model):
    """One profile per person, created the first time they open it; deleting the account deletes it."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="member_profile"
    )
    handle = models.CharField(max_length=20, unique=True)  # random, never the name or the email
    # C10's choice, unchanged so the migration only adds: every section without an audience of its own follows it (PV1).
    visibility = models.CharField(max_length=10, choices=VISIBILITIES, default=PRIVATE)
    public_since = models.DateTimeField(
        null=True, blank=True
    )  # when the member last made it public
    skill_alerts = models.BooleanField(
        default=False
    )  # OP1: the member wants a notice when a role near them asks for a skill they declared
    created_at = models.DateTimeField(auto_now_add=True)
    # The member's photo (1:1) and banner (3:1) of E1b: a link to the stored image, cleared (never the profile deleted) when the image row goes.
    photo = models.ForeignKey(
        "media.Image", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    banner = models.ForeignKey(
        "media.Image", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    # How the member lays out their page (PV1c, apps/profiles/look.py): each an addition with a default that keeps today's page.
    accent = models.CharField(
        max_length=16, blank=True, default=""
    )  # a key of look.ACCENTS; "" is the track's colour
    avatar_pose = models.CharField(
        max_length=20, blank=True, default=""
    )  # a pose of the guide kit; "" is the photo or initials
    avatar = models.JSONField(
        default=dict, blank=True
    )  # AV1 (apps/profiles/avatar.py): part names for skin, hair, face, accessories and background; {} is no built avatar
    block_order = models.JSONField(
        default=list, blank=True
    )  # block keys in the member's order; the rest follow in their own
    hidden_blocks = models.JSONField(
        default=list, blank=True
    )  # block keys nobody else sees, whatever their audience
    pin_kind = models.CharField(
        max_length=16, blank=True, default=""
    )  # a kind of look.PINS; "" is no highlight
    pin_ref = models.CharField(
        max_length=60, blank=True, default=""
    )  # which one of that kind (a badge key)

    def __str__(self):
        return self.handle

    @property
    def audience(self):
        """C10's choice as an audience of apps.audience: Public when public, Only me otherwise (anything unknown hides)."""
        return PUBLIC if self.visibility == PUBLIC else ONLY_ME


class ProfileSection(Shared):
    """A section of the profile with an audience of its own (and, for Chosen connections, its lists). A section without a row follows the profile's audience."""

    profile = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name="sections")
    key = models.CharField(max_length=16, choices=SECTIONS)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["profile", "key"], name="profiles_one_row_per_section")
        ]

    def __str__(self):
        return f"{self.profile_id} · {self.key}: {self.audience}"


class MemberSkill(models.Model):
    """A skill the member declares (a key from data/skills.json). Shown on the profile beside the endorsed and used ones, and the key to skill alerts."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="declared_skills"
    )
    skill = models.CharField(max_length=40)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(fields=["user", "skill"], name="one_declared_skill_each")
        ]

    def __str__(self):
        return f"{self.user_id} · {self.skill}"


class ViewDay(models.Model):
    """How many times one item of a member was viewed on one UTC day (IM1, legal item 151a). A total and nothing else: no viewer, address, session or time of day is stored, so nobody can be traced from it. `owner` is whose item it is; deleting the account deletes the totals."""

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    kind = models.CharField(
        max_length=20
    )  # "profile" today; photos, memories, reviews and recaps when built
    item = models.PositiveIntegerField(
        default=0
    )  # the item's own number; 0 for the profile page as a whole
    day = models.DateField()
    count = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["owner", "kind", "item", "day"], name="profiles_one_total_a_day"
            )
        ]
        indexes = [models.Index(fields=["day"], name="profiles_viewday_day")]

    def __str__(self):
        return f"{self.kind} {self.item} on {self.day}: {self.count}"

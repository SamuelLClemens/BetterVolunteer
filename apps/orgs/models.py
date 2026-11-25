"""Organizations (nonprofits and businesses), the people who run them with a role, pending team invitations, the documents a church or public agency gives the reviewer (G1c), and the registry tables (C3)."""

from django.conf import settings
from django.core.validators import URLValidator
from django.db import models
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

KINDS = [("nonprofit", _("Nonprofit")), ("business", _("Business"))]
STATUSES = [
    ("pending", _("Waiting for approval")),
    ("approved", _("Approved")),
    ("rejected", _("Not approved")),
    ("closed", _("Closed")),
]
ROLES = [
    ("owner", _("Owner")),
    ("admin", _("Admin")),
    ("coordinator", _("Coordinator")),
    ("staff", _("Staff")),
]
COUNTRIES = [("IL", _("Israel")), ("US", _("United States")), ("other", _("Another country"))]


class Organization(models.Model):
    """A nonprofit or a business that people run. Its public page shows once an administrator approves it."""

    kind = models.CharField(max_length=10, choices=KINDS)
    name = models.CharField(max_length=120)
    slug = models.SlugField(
        max_length=60, unique=True
    )  # fixed at registration, so links keep working
    summary = models.CharField(max_length=160, blank=True)
    description = models.TextField(max_length=2000, blank=True)
    country = models.CharField(max_length=5, choices=COUNTRIES, default="IL")
    city = models.CharField(max_length=80, blank=True)
    website = models.URLField(blank=True, validators=[URLValidator(schemes=["http", "https"])])
    contact_email = models.EmailField(
        blank=True
    )  # NP1: the team's own public contact, shown only while data/org_profile.json is on
    contact_phone = models.CharField(max_length=30, blank=True)
    banner = models.ForeignKey(
        "media.Image", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )  # NP1: the team's own wide picture (kind org_cover), shown only while data/org_profile.json is on
    logo = models.ForeignKey(
        "media.Image", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )  # BZ1: a business's own logo (kind biz_logo); its banner is `banner` (kind biz_banner); both shown only while data/business_page.json images_enabled is on
    status = models.CharField(max_length=10, choices=STATUSES, default="pending")
    status_note = models.CharField(
        max_length=300, blank=True
    )  # shown to the team (why, or what to fix)
    created_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("orgs:page", kwargs={"org": self.slug})

    @property
    def is_approved(self):
        return self.status == "approved"


class Membership(models.Model):
    """One person's role in one organization."""

    org = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="memberships")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="memberships"
    )
    role = models.CharField(max_length=12, choices=ROLES, default="staff")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]
        constraints = [models.UniqueConstraint(fields=["org", "user"], name="one_role_per_person")]

    def __str__(self):
        return f"{self.user} · {self.org} · {self.role}"


class TeamInvite(models.Model):
    """An email address invited to join a team; the person sees it after logging in with that address."""

    org = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="invites")
    email = models.EmailField()  # stored lower case
    role = models.CharField(max_length=12, choices=ROLES, default="staff")
    invited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]
        constraints = [
            models.UniqueConstraint(fields=["org", "email"], name="one_invite_per_email")
        ]

    def __str__(self):
        return f"{self.email} · {self.org} · {self.role}"


DOCUMENT_KINDS = [
    ("tax", _("Tax authority letter")),
    ("body", _("Denomination or parent body letter")),
    ("agency", _("Official letter for the agency")),
    ("other", _("Another document")),
]


class ClaimDocument(models.Model):
    """A document a church or public agency gave the reviewer. The bytes sit in the private `claim_documents` storage; they are deleted when the claim is decided and the row stays as the record (G1c)."""

    org = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="documents")
    kind = models.CharField(max_length=10, choices=DOCUMENT_KINDS)
    stored_as = models.CharField(
        max_length=60, blank=True
    )  # random name in storage; empty once deleted
    original_name = models.CharField(
        max_length=120
    )  # what the person called it; display only, never a path
    content_type = models.CharField(
        max_length=20
    )  # found by reading the file, never from the browser
    size = models.PositiveIntegerField()
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)
    purged_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["uploaded_at", "id"]

    def __str__(self):
        return f"{self.org} · {self.kind} · {self.original_name}"


# --- Registry tables (C3) ---------------------------------------------------------------------
# One row per organization in a country's official list, loaded by `manage.py load_registry`.
# Small integers and a date keep the US table (about 1.25 million rows) near 150 MB on Neon Free.


class RegistryStatus(models.IntegerChoices):
    ACTIVE = 1, _("Active")
    INACTIVE = 2, _("Not active")  # struck off, dissolved or winding up, as the register says


class RegistryKind(models.IntegerChoices):
    PUBLIC_CHARITY = 1, _("Public charity")  # US: listed in IRS Publication 78 with code PC
    ASSOCIATION = 2, _("Registered association (amuta)")  # Israel: Registrar of Amutot
    GROUP_SUBORDINATE = 3, _("Group-ruling subordinate")  # US: IRS EO BMF, affiliation code 9
    CHURCH = 4, _("Church")  # US: IRS EO BMF, foundation code 10
    COMPANY = 5, _("Public-benefit company")  # Israel: listed with the Registrar of Amutot
    ENDOWMENT = 6, _("Public endowment")  # Israel: Registrar of Endowments
    PUBLIC_SCHOOL = (
        7,
        _("Public school"),
    )  # US: NCES Common Core of Data (L7, off until legal item 51)
    PUBLIC_LIBRARY = (
        8,
        _("Public library"),
    )  # US: IMLS Public Libraries Survey (L7, off until legal item 52)
    LOCAL_AUTHORITY = (
        9,
        _("Local authority"),
    )  # Israel: data.gov.il municipal-authorities (L7, off until legal item 53)
    EDUCATION_INSTITUTION = (
        10,
        _("Educational institution"),
    )  # Israel: Ministry of Education institutions (L7, off until legal item 54)


PUBLIC_KINDS = (
    RegistryKind.PUBLIC_SCHOOL,
    RegistryKind.PUBLIC_LIBRARY,
    RegistryKind.LOCAL_AUTHORITY,
    RegistryKind.EDUCATION_INSTITUTION,
)  # institutions of the further lists: browsed and searched like the rest, never claimed as a nonprofit (L7)


class RegistryEntry(models.Model):
    """One organization in an official register. The key is the pair (country, identifier): the index the lookups use."""

    pk = models.CompositePrimaryKey("country", "identifier")
    status = models.PositiveSmallIntegerField(choices=RegistryStatus, default=RegistryStatus.ACTIVE)
    kind = models.PositiveSmallIntegerField(choices=RegistryKind)
    loaded_at = models.DateField()  # the day this row was added or last changed by a load
    country = models.CharField(max_length=2)  # ISO 3166-1 alpha-2
    identifier = models.CharField(max_length=20)  # digits only (EIN, amuta number)
    name = models.CharField(max_length=200)
    name_alt = models.CharField(
        max_length=200, blank=True
    )  # the other-language name, when the register gives one
    city = models.CharField(max_length=80, blank=True)

    class Meta:
        indexes = [
            models.Index(
                fields=["country", "city"],
                condition=models.Q(status=RegistryStatus.ACTIVE),
                name="registry_by_city",
            )  # the browse pages: the cities of a country and the entries of one city (L7)
        ]

    def __str__(self):
        return f"{self.country} {self.identifier} {self.name}"


CLAIM_STATES = [
    ("matched", _("Matched")),
    ("inactive", _("Matched, but not active")),
    ("unmatched", _("Not found")),
]


class RegistryClaim(models.Model):
    """The register number a registrant gave, with what the register said then, kept for the admin reviewer."""

    org = models.OneToOneField(
        Organization, on_delete=models.CASCADE, related_name="registry_claim"
    )
    country = models.CharField(max_length=2)
    identifier = models.CharField(max_length=20)
    state = models.CharField(max_length=10, choices=CLAIM_STATES, verbose_name="registry result")
    official_name = models.CharField(max_length=200, blank=True)
    official_name_alt = models.CharField(max_length=200, blank=True)
    official_city = models.CharField(max_length=80, blank=True)
    checked_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["country", "identifier"], name="claim_by_number")]

    def __str__(self):
        return f"{self.org} · {self.country} {self.identifier} · {self.state}"


class Enrichment(models.Model):
    """What free public sources say about one register entry, copied in on demand (R3): mission, address, phone, public contact, website, programs, and the two pictures taken from the nonprofit's own website. A claiming owner's own words and pictures always win over this row; `hidden` withdraws all of it."""

    country = models.CharField(max_length=2)
    identifier = models.CharField(max_length=20)
    fetched_at = models.DateTimeField()
    state = models.CharField(max_length=5, default="ok")  # "ok" (something found) or "empty"
    sources = models.CharField(max_length=60, blank=True)  # "propublica,irs990,website,datagov"
    mission = models.CharField(max_length=1000, blank=True)
    address = models.CharField(max_length=200, blank=True)
    phone = models.CharField(max_length=30, blank=True)
    email = models.CharField(
        max_length=120, blank=True
    )  # only an address the site itself publishes
    website = models.CharField(max_length=200, blank=True)
    programs = models.JSONField(default=list, blank=True)  # up to 6 short lines
    revenue = models.BigIntegerField(null=True, blank=True)  # the size that orders a batch
    logo = models.ForeignKey(
        "media.Image", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    cover = models.ForeignKey(
        "media.Image", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    images_from = models.CharField(max_length=120, blank=True)  # the host the pictures came from
    hidden = models.BooleanField(default=False)  # an owner or staff withdrew everything imported

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["country", "identifier"], name="one_enrichment")
        ]

    def __str__(self):
        return f"{self.country} {self.identifier} · {self.state}"


class RemovalRequest(models.Model):
    """A visitor's request to withdraw the imported details of an unclaimed page (R3). Kept for staff, who hide the page's details in the admin; nothing is hidden by the request itself, so nobody can blank another nonprofit's page."""

    country = models.CharField(max_length=2)
    identifier = models.CharField(max_length=20)
    note = models.CharField(max_length=500, blank=True)
    email = models.EmailField(blank=True)  # optional, only to answer the sender
    created_at = models.DateTimeField(auto_now_add=True)
    handled = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["country", "identifier"], name="removal_by_number")]

    def __str__(self):
        return f"{self.country} {self.identifier}"

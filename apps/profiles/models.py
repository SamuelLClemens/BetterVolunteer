"""A member's profile settings: a random public handle and who may see the page (private until the member chooses otherwise). The numbers on the page are computed from verified hours, never stored."""

from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

PRIVATE, PUBLIC = "private", "public"
VISIBILITIES = [
    (PRIVATE, _("Only me")),
    (PUBLIC, _("Anyone with the link")),
]


class Profile(models.Model):
    """One profile per person, created the first time they open it; deleting the account deletes it."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="member_profile"
    )
    handle = models.CharField(max_length=20, unique=True)  # random, never the name or the email
    visibility = models.CharField(max_length=10, choices=VISIBILITIES, default=PRIVATE)
    public_since = models.DateTimeField(
        null=True, blank=True
    )  # when the member last made it public
    created_at = models.DateTimeField(auto_now_add=True)
    # The member's photo (1:1) and banner (3:1) of E1b: a link to the stored image, cleared (never the profile deleted) when the image row goes.
    photo = models.ForeignKey(
        "media.Image", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    banner = models.ForeignKey(
        "media.Image", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    def __str__(self):
        return self.handle

    @property
    def is_public(self):
        return self.visibility == PUBLIC

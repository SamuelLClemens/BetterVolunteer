"""One row per image a member stored (E1): who, what for, the random key of its file, its size, when it came and when it was removed."""

from django.conf import settings
from django.db import models
from django.db.models import Q


class Image(models.Model):
    """The file sits in the private `images` storage under `images/<key>.jpg`; the row is the record and stays after removal (the key is cleared once the file is deleted)."""

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.CASCADE, related_name="images"
    )  # empty for a picture copied from a nonprofit's own website (R3), which no member owns
    kind = models.CharField(max_length=24)  # what it is for ("photo", "banner" from E1b)
    key = models.CharField(
        max_length=32, blank=True
    )  # 32 random hex characters; empty once the file is deleted
    size = models.PositiveIntegerField()  # bytes of the stored file, after re-encoding
    created = models.DateTimeField(auto_now_add=True)
    removed = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created", "id"]
        indexes = [models.Index(fields=["owner", "created"], name="media_image_owner_created")]
        constraints = [
            models.UniqueConstraint(
                fields=["key"], condition=~Q(key=""), name="media_image_key_unique"
            )
        ]

    def __str__(self):
        return f"{self.kind} · {self.created:%Y-%m-%d}"

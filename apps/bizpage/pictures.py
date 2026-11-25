"""A business's logo and banner (slice BZ1; legal item 163, OFF): the two stored-picture kinds, who may fetch them, the one address every page uses (the offers wall, the page, the directory, the sticker) and the team's replace and remove."""

from django.db.models import Q
from django.urls import reverse

from apps.media import services as media
from apps.orgs.models import Organization

from . import config

LOGO, BANNER = "biz_logo", "biz_banner"
KINDS = (LOGO, BANNER)
FIELD = {LOGO: "logo", BANNER: "banner"}  # the Organization column that holds each kind


def can_fetch(image, viewer):
    """Anyone may fetch the logo or banner an approved business uses now, while the switch is on. The member who uploaded it always may (the media rules)."""
    if not config.settings().images_enabled:
        return False
    mine = Q(logo=image) | Q(banner=image)
    return Organization.objects.filter(mine, kind="business", status="approved").exists()


def address(image, kind):
    """The public address of a stored picture of this kind, or "" when there is none, it was removed or it is another kind of picture."""
    if image is None or image.removed is not None or not image.key or image.kind != kind:
        return ""
    return reverse("media:image", args=[image.key])


def _shown(business):
    return config.settings().images_enabled and business.kind == "business" and business.is_approved


def logo_address(business):
    """The address of the business's logo as pages show it, or "" (no logo, switch off, not approved). The offers wall reads it through `wall.logo_url` and nowhere else."""
    if business.logo_id is None or not _shown(business):
        return ""
    return address(business.logo, LOGO)


def banner_address(business):
    """The address of the business's banner as the page shows it, or ""."""
    if business.banner_id is None or not _shown(business):
        return ""
    return address(business.banner, BANNER)


def replace(user, business, kind, upload):
    """Keep `upload` as the business's logo or banner and take the old picture out of use. Raises `media.ImageError` or `media.Unavailable` with a sentence for the team."""
    field = FIELD[kind]
    fresh = media.accept(user, upload, kind)
    old = getattr(business, field)
    setattr(business, field, fresh)
    business.save(update_fields=[field])
    if old is not None:
        media.remove(old)
    return fresh


def remove(business, kind):
    """Take the business's logo or banner away and delete its file; safe when there is none."""
    field = FIELD[kind]
    old = getattr(business, field)
    if old is None:
        return
    setattr(business, field, None)
    business.save(update_fields=[field])
    media.remove(old)

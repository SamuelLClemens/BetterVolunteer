"""The photo (1:1) and banner (3:1) of a profile (E1b): add, replace and remove them, which of them a viewer sees, and the rule that lets a public profile's pictures be fetched. Storing, re-encoding and the crop itself are `apps.media`; the image is public only while its profile is."""

from collections import namedtuple

from django.contrib.auth.models import AnonymousUser
from django.db import transaction

from apps.media import crop
from apps.media import services as media
from apps.safety import hide

from . import services
from .models import Profile

SPECS = {
    "photo": crop.Spec(1, 1, 640),
    "banner": crop.Spec(3, 1, 1500),
}  # ratio and widest kept, in pixels: a retina avatar and a link preview need no more, and a page never serves more than it can show
KINDS = tuple(SPECS)
Shown = namedtuple("Shown", "photo banner")  # the Image rows a viewer may see, or None


def enabled():
    """Pictures exist only where the private image storage is configured (not yet in production)."""
    return media.enabled()


def public_photo(profile):
    """The photo anyone could see on this profile right now (for the link preview), or None."""
    return shown(profile, AnonymousUser()).photo


def _live(image):
    return image if image is not None and image.removed is None and image.key else None


def shown(profile, viewer):
    """The photo and banner this viewer may see on this profile's page. The owner sees both always (a hidden one comes with its notice); anyone else only while the profile is public and the image not hidden by our team. The caller has already checked that the viewer may open the page."""
    if not enabled():
        return Shown(None, None)
    owner = viewer.is_authenticated and viewer.pk == profile.user_id
    found = []
    for kind in KINDS:
        image = _live(getattr(profile, kind))
        if (
            image is not None
            and not owner
            and not (profile.is_public and not hide.is_hidden(image))
        ):
            image = None
        found.append(image)
    return Shown(*found)


def can_fetch(image, viewer):
    """The rule `apps.media` asks for kinds "photo" and "banner" (registered at start-up): the picture the owner's profile uses now, and only for those who may open that profile as it is for them (public, account active, not hidden). A picture no profile uses is nobody's but its owner's. Hidden pictures never get here (media checks that first)."""
    profile = Profile.objects.select_related("user").filter(user_id=image.owner_id).first()
    if profile is None or getattr(profile, f"{image.kind}_id") != image.pk:
        return False
    return services.can_view(viewer, profile)


def set_picture(user, kind, upload, post):
    """Make `upload` the member's photo or banner: cut on the server (the member's rectangle in `post` is checked, the centre is used without one), re-encoded, saved first; only then is the old one removed. Raises `apps.media.encode.ImageError` with a message for the member; nothing changes then."""
    spec = SPECS[kind]
    cut = crop.from_post(post, spec)  # refused before the upload is read when it is hostile
    profile = services.profile_for(user)
    image = media.accept(
        user, upload, kind, crop=cut
    )  # outside any transaction: the file is written first
    try:
        with transaction.atomic():
            profile = Profile.objects.select_for_update().get(pk=profile.pk)
            old = getattr(profile, kind)
            setattr(profile, kind, image)
            profile.save(update_fields=[kind])
            if old is not None:
                media.remove(old)  # its file goes when this commits
    except Exception:
        media.remove(image)  # never leave a picture nobody uses
        raise
    return image


def remove_picture(user, kind):
    """Take the member's photo or banner away (initials come back; the avatar builder, AV1, does not exist yet). True when there was one."""
    profile = services.profile_for(user)
    with transaction.atomic():
        profile = Profile.objects.select_for_update().get(pk=profile.pk)
        old = getattr(profile, kind)
        if old is None:
            return False
        setattr(profile, kind, None)
        profile.save(update_fields=[kind])
        media.remove(old)
    return True

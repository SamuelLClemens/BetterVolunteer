"""Template tags of the guide character (TR2): `{% mascot "wave" %}` draws one pose and is the only way a page places it; `{% mascot_poses as names %}` lists the poses for the style guide; `{% brand_mark default %}` gives the header logo mark's address (the default one unless the Israel-facing globe is on)."""

from django import template
from django.utils.html import format_html

from apps.mascot import kit

register = template.Library()


@register.simple_tag
def mascot(pose, size="md"):
    """One `<img>` of the pose in the page's language and direction (size sm, md or lg), or nothing while the kit is off or lacks the pose."""
    found = kit.pose(pose)
    if found is None:
        return ""
    return format_html(
        '<img class="mascot mascot--{}{}" src="{}" alt="{}" width="{}" height="{}" data-pose="{}" decoding="async">',
        size if size in kit.SIZES else "md",
        " mascot--flip" if found.mirrored else "",
        found.url,
        found.alt,
        found.width,
        found.height,
        found.key,
    )


@register.simple_tag
def brand_mark(default):
    """The header logo mark's address: `default` itself unless the Israel-facing globe is on (the Israeli instance only, OFF as shipped)."""
    return kit.mark(default)


@register.simple_tag
def mascot_poses():
    """The pose names the kit holds, for the style guide."""
    return kit.keys()

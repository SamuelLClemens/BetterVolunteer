"""Template tag that shows the team's link to its job openings only while the switch is on."""

from django import template
from django.urls import reverse
from django.utils.html import format_html
from django.utils.translation import gettext as _

from apps.jobs import config, services

register = template.Library()


@register.simple_tag
def jobs_manage_link(org):
    """A link paragraph to the team's job page, or nothing while jobs are off or the organization cannot post."""
    if not config.enabled() or not services.runs_jobs(org):
        return ""
    url = reverse("jobs:manage", kwargs={"org": org.slug})
    return format_html('<p class="aside"><a href="{}">{}</a></p>', url, _("Post job openings"))

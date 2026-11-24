"""The benefit engine's daily run on the Clock page (G5): expire held units, return unused ones, release today's share of each offer and hold units for members."""

from io import StringIO

from django.core.management import call_command

from apps.sandbox.registry import job


@job(
    "allocate_benefits", "Benefits: expire, return, release today's units and hold them for members"
)
def allocate_benefits():
    out = StringIO()
    call_command("allocate_benefits", stdout=out)
    return out.getvalue().strip().splitlines()

"""The clean-up of RT1 on the Clock page: delete red flags that have ended, and records about anyone now under 18."""

from io import StringIO

from django.core.management import call_command

from apps.sandbox.registry import job


@job("purge_ratings", "Ratings: delete red flags that have ended")
def purge_ratings():
    out = StringIO()
    call_command("purge_ratings", stdout=out)
    return out.getvalue().strip().splitlines()

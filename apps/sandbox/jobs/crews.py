"""The held places of SO1 on the Clock page: lapse the places whose time has passed, tell the people and offer the places to the waiting lists."""

from io import StringIO

from django.core.management import call_command

from apps.sandbox.registry import job


@job("lapse_holds", "Crews: lapse held places whose time has passed")
def lapse_holds():
    out = StringIO()
    call_command("lapse_holds", stdout=out)
    return out.getvalue().strip().splitlines()

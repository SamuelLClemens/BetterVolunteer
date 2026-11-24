"""Seed (PV1a, PV1b): connections and a named list among the test people, Sam's profile split by audience, so each person in docs/TESTING.md sees a different part of his page at /en/u/sam-seasoned/, a request from Finn waiting for Nora, and Nora's first-run setup taken (her name and level reach her connections, so Sam's Connections page names her)."""

from django.db.models import Q

from apps.audience.models import (
    ASKED,
    CHOSEN,
    CONNECTED,
    CONNECTIONS,
    ONLY_ME,
    PUBLIC,
    Connection,
    ConnectionList,
    ListEntry,
)
from apps.profiles import editor, sections
from apps.profiles import services as profiles
from apps.profiles.models import MemberSkill
from apps.sandbox import helpers
from apps.sandbox.registry import seed

HANDLE = "sam-seasoned"  # a fixed address for the test lines; a real member's handle is random


def _between(asker, asked, state):
    pair = Q(asker=asker, asked=asked) | Q(asker=asked, asked=asker)
    if not Connection.objects.filter(pair).exists():
        Connection.objects.create(asker=asker, asked=asked, state=state)


@seed("audiences: connections, a list and Sam's profile by audience", order=50)
def audiences():
    sam, nora, cora, leo = (helpers.user(k) for k in ("seasoned", "new", "coordinator", "lead"))
    finn = helpers.user("fresh")
    _between(nora, sam, CONNECTED)
    _between(sam, cora, CONNECTED)
    _between(leo, sam, ASKED)  # a request Sam has not answered: not a connection
    _between(finn, nora, ASKED)  # PV1b: Nora answers it on /en/connections/
    editor.set_up(nora, "suggested")  # PV1b: name, photo and level for her connections
    crew, _created = ConnectionList.objects.get_or_create(owner=sam, name="Food bank crew")
    ListEntry.objects.get_or_create(connection_list=crew, person=cora)
    MemberSkill.objects.get_or_create(user=sam, skill="teamwork")
    profile = profiles.profile_for(sam)
    if profile.handle != HANDLE:
        profile.handle = HANDLE
        profile.save(update_fields=["handle"])
    profiles.set_visibility(sam, PUBLIC)  # name, photo, banner, level and badges: anyone
    sections.set_section(sam, sections.STATS, CONNECTIONS)
    sections.set_section(sam, sections.SKILLS, CHOSEN, [crew.pk])
    sections.set_section(sam, sections.ENDORSEMENTS, ONLY_ME)

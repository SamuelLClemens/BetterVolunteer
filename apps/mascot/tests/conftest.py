"""Shared fixtures for the mascot tests: the member home people, and `replace_kit`, which swaps the kit's folder and data file for one test while no template changes."""

import json

import pytest
from django.template import Context, Template

from apps.core import data as core_data
from apps.home.tests.conftest import (  # noqa: F401  (people, verified hours and the English reset shared with the member home tests)
    admin_user,
    coordinator,
    english,
    give_hours,
    member,
    org,
    owner,
    second_volunteer,
    staff_user,
    volunteer,
)
from apps.mascot import kit

POSES = ("wave", "cheer", "think", "point")


def replacement(name="Captain Test", poses=POSES, left_facing=False):
    """A whole other character: another name, other file names, other words and another credit."""
    return {
        "enabled": True,
        "name": name,
        "poses": {
            pose: {
                "file": f"hero-{pose}.png",
                **({"rtl": f"hero-{pose}-left.png"} if left_facing else {}),
                "alt": {"label": f"REPLACED %(name)s {pose} picture."},
                "credit": "A test illustrator.",
            }
            for pose in poses
        },
    }


def draw(source):
    """What the tags in `source` print."""
    return Template("{% load mascot %}" + source).render(Context())


@pytest.fixture
def style_staff(django_user_model):
    """Staff who may open the style guide (the same kind of account the style guide's own tests use)."""
    return django_user_model.objects.create_user("style.staff@example.com", is_staff=True)


@pytest.fixture
def replace_kit(monkeypatch, tmp_path):
    """`replace_kit(data, folder)`: from here on this test reads that data file and that static folder instead of the shipped kit."""

    def apply(data, folder="brand/replacement"):
        file = tmp_path / "mascot.json"
        file.write_text(json.dumps(data), encoding="utf-8")
        real = core_data.path
        monkeypatch.setattr(
            core_data,
            "path",
            lambda name, country=None: file if name == "mascot" else real(name, country),
        )
        monkeypatch.setattr(kit, "FOLDER", folder)

    return apply

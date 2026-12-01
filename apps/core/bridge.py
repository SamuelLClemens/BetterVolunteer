"""The bridge between the country sites (package E, docs/map-door-design.md): the switches of data/bridge.json (a file that cannot be read means OFF), each live country's own host from data/countries/<cc>/market.json, the map door's rings, and the one safe way to build an address on the other country's host. It imports nothing of markets, so markets may read it."""

import json
import logging
import re
from dataclasses import dataclass, field
from functools import cache

from django.utils.http import url_has_allowed_host_and_scheme

from . import data

logger = logging.getLogger(__name__)
# A host name of letters, digits and hyphens in dot-separated labels, with no port, user, path or scheme.
HOST = re.compile(r"^(?=.{1,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$")
WIDTH, HEIGHT = 720, 282  # the map's viewBox: 2 units a degree, 180 W to 180 E and 81 N to 60 S


@dataclass(frozen=True)
class Settings:
    map_enabled: bool = False
    door_only: bool = False
    mirror_enabled: bool = False
    sites: dict = field(default_factory=dict)


@cache
def settings():
    try:
        raw = json.loads((data.ROOT / "bridge.json").read_text(encoding="utf-8"))
        sites = {
            str(code).upper(): (float(lon), float(lat)) for code, (lon, lat) in raw["sites"].items()
        }
        return Settings(
            map_enabled=raw["map_enabled"] is True,
            door_only=raw["door_only"] is True,
            mirror_enabled=raw["mirror_enabled"] is True,
            sites=sites,
        )
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        logger.warning("data/bridge.json is missing or malformed: the bridge is off")
        return Settings()


def map_on():
    return settings().map_enabled


def door_only():
    return settings().door_only


def mirror_on():
    return settings().mirror_enabled


def host(code):
    """The country's own host from the static table, or "" when the file has none or it is not a plain host name."""
    try:
        value = str(data.load("market", code)["host"]).strip().lower()
    except (OSError, ValueError, KeyError, TypeError):
        return ""
    return value if HOST.match(value) else ""


def point(lon, lat):
    """A place on the map door, in viewBox units (equirectangular)."""
    return round(2 * (lon + 180), 1), round(2 * (81 - lat), 1)


def safe_path(path):
    """True for a path of this site that may be carried to another host: one leading slash (never two), no backslash, no space or control character."""
    return (
        isinstance(path, str)
        and path.startswith("/")
        and not path.startswith("//")
        and "\\" not in path
        and not any(ord(char) <= 32 or ord(char) == 127 for char in path)
    )


def address(code, path, own_hosts=()):
    """https://<the country's host><path>, or "" when the host is missing or one of `own_hosts` (no loop) or the path is not safe. The host never comes from the request."""
    target = host(code)
    own = {str(name).split(":")[0].lower() for name in own_hosts if name}
    if not target or target in own or not safe_path(path):
        return ""
    url = f"https://{target}{path}"
    return url if url_has_allowed_host_and_scheme(url, {target}, require_https=True) else ""

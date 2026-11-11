"""The founder's draft switches and numbers for rich nonprofit pages, read once from data/enrichment.json (DRAFT: founder to confirm)."""

import json
from dataclasses import dataclass
from functools import cache
from pathlib import Path

SOURCE = Path(__file__).resolve().parent.parent.parent.parent / "data" / "enrichment.json"
USER_AGENT = "BetterVolunteerBot/1.0 (+https://bettervolunteer.org/; reads a nonprofit's front page, robots.txt and two pictures)"


@dataclass(frozen=True)
class Settings:
    show: bool  # pages show imported content
    fetch_on_open: bool  # the first open of a page asks the fast sources
    website_images: bool  # the batch may read a nonprofit's own homepage and copy its two pictures
    index_unclaimed: bool  # an unclaimed page with real content may be indexed
    open_per_hour: int
    retry_days: int
    open_timeout_seconds: int
    site_timeout_seconds: int
    site_max_bytes: int
    image_max_bytes: int
    logo_side: int
    cover_side: int
    batch_ceiling_mb: int


@cache
def settings():
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    return Settings(**{name: data[name] for name in Settings.__dataclass_fields__})

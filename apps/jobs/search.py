"""The public job search: openings of ONE market (M1), narrowed by cause, type, remote and a typed place. Bounded: at most `max_scan` openings are read, at most `max_results` shown."""

from dataclasses import dataclass

from apps.nearme import places

from . import config, services


@dataclass
class Result:
    jobs: list
    capped: bool = False


def find(market, cause="", kind="", remote_only=False, origin=None, radius_km=0):
    """Newest first; with a typed place (`origin`), openings within `radius_km` nearest first, then remote ones. Remote only drops the rest."""
    rows = services.visible().filter(country=market, org__country=market)
    if cause:
        rows = rows.filter(cause=cause)
    if kind:
        rows = rows.filter(kind=kind)
    if remote_only:
        rows = rows.filter(remote=True)
    cap, limit = config.settings().max_scan, config.settings().max_results
    rows = list(rows.order_by("-posted_on", "-id")[:cap])
    if origin and not remote_only:
        near, far = [], []
        for job in rows:
            if job.latitude is not None:
                km = places.distance_km(
                    origin.latitude, origin.longitude, job.latitude, job.longitude
                )
                if km <= radius_km:
                    job.km = km
                    near.append(job)
                    continue
            if job.remote:
                far.append(job)
        near.sort(key=lambda job: (job.km, -job.posted_on.toordinal(), job.pk))
        rows = near + far
    return Result(rows[:limit], capped=len(rows) > limit)

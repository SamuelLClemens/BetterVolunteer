"""The geofence: how far a point is from a venue and whether it is inside the radius (used by check-in, C7)."""

from math import asin, cos, radians, sin, sqrt

EARTH_RADIUS_M = 6_371_000


def distance_m(lat1, lng1, lat2, lng2):
    """Great-circle distance in metres between two latitude and longitude pairs (haversine)."""
    lat1, lng1, lat2, lng2 = (radians(float(v)) for v in (lat1, lng1, lat2, lng2))
    a = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lng2 - lng1) / 2) ** 2
    return 2 * EARTH_RADIUS_M * asin(sqrt(a))


def inside(event, lat, lng):
    """True when the point is within the day's radius; the point itself is never stored (docs/PLAN.md)."""
    return distance_m(event.latitude, event.longitude, lat, lng) <= event.radius_m

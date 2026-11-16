"""Event structured data (schema.org JSON-LD) for a volunteer day, so search engines can list it. A day is never marked up as a job posting: a volunteer day is not a job."""

import json

from django.utils.safestring import mark_safe


def event_data(event, url, org_url, site=True):
    """The markup as a dict, or None for a day that is cancelled or over (it must not be advertised). A private site gives no street to anyone but its volunteers and team (OP1)."""
    if event.is_cancelled or event.has_ended:
        return None
    if event.remote:
        location = {"@type": "VirtualLocation", "url": url}
        mode = "https://schema.org/OnlineEventAttendanceMode"
    else:
        address = {"@type": "PostalAddress"}
        if site:
            address["streetAddress"] = event.address
        if event.city:
            address["addressLocality"] = event.city
        if event.country != "other":
            address["addressCountry"] = event.country
        location = {"@type": "Place", "name": event.venue_name, "address": address}
        mode = "https://schema.org/OfflineEventAttendanceMode"
    data = {
        "@context": "https://schema.org",
        "@type": "Event",
        "name": event.title,
        "startDate": event.local_start.isoformat(),
        "endDate": event.local_end.isoformat(),
        "eventStatus": "https://schema.org/EventScheduled",
        "eventAttendanceMode": mode,
        "location": location,
        "organizer": {"@type": "Organization", "name": event.org.name, "url": org_url},
        "url": url,
    }
    if event.description:
        data["description"] = event.description
    return data


def as_script(data):
    """JSON for a `<script type="application/ld+json">` block: < > & are escaped so text cannot close the tag."""
    text = json.dumps(data, ensure_ascii=False)
    return mark_safe(  # noqa: S308  (JSON with < > & escaped cannot close the script tag)
        text.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    )

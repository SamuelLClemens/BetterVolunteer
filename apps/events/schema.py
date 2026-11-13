"""JobPosting structured data (schema.org JSON-LD) for an open volunteer day, so search engines can list it."""

import json

from django.utils.safestring import mark_safe


def job_posting(event, url, org_url, site=True):
    """The markup as a dict, or None for a day that is cancelled or over (it must not be advertised)."""
    if event.is_cancelled or event.has_ended:
        return None
    address = {"@type": "PostalAddress", "addressCountry": event.country}
    if (
        site
    ):  # a private site shows no street and no pin to anyone but its volunteers and team (OP1)
        address["streetAddress"] = event.address
    if event.city:
        address["addressLocality"] = event.city
    if event.country == "other":
        del address["addressCountry"]
    place = {"@type": "Place", "name": event.venue_name, "address": address}
    if site and not event.remote:
        place["geo"] = {
            "@type": "GeoCoordinates",
            "latitude": float(event.latitude),
            "longitude": float(event.longitude),
        }
    posting = {
        "@context": "https://schema.org",
        "@type": "JobPosting",
        "title": event.title,
        "description": event.description or event.title,
        "employmentType": "VOLUNTEER",
        "datePosted": event.created_at.date().isoformat(),
        "validThrough": event.local_end.isoformat(),
        "url": url,
        "hiringOrganization": {"@type": "Organization", "name": event.org.name, "sameAs": org_url},
    }
    if event.remote:
        posting["jobLocationType"] = "TELECOMMUTE"  # Google's way to say the work is done online
    else:
        posting["jobLocation"] = place
    return posting


def as_script(data):
    """JSON for a `<script type="application/ld+json">` block: < > & are escaped so text cannot close the tag."""
    text = json.dumps(data, ensure_ascii=False)
    return mark_safe(  # noqa: S308  (JSON with < > & escaped cannot close the script tag)
        text.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    )

"""JobPosting structured data (schema.org JSON-LD) for an open volunteer day, so search engines can list it."""

import json

from django.utils.safestring import mark_safe


def job_posting(event, url, org_url):
    """The markup as a dict, or None for a day that is cancelled or over (it must not be advertised)."""
    if event.is_cancelled or event.has_ended:
        return None
    address = {
        "@type": "PostalAddress",
        "streetAddress": event.address,
        "addressCountry": event.country,
    }
    if event.city:
        address["addressLocality"] = event.city
    if event.country == "other":
        del address["addressCountry"]
    return {
        "@context": "https://schema.org",
        "@type": "JobPosting",
        "title": event.title,
        "description": event.description or event.title,
        "employmentType": "VOLUNTEER",
        "datePosted": event.created_at.date().isoformat(),
        "validThrough": event.local_end.isoformat(),
        "url": url,
        "hiringOrganization": {"@type": "Organization", "name": event.org.name, "sameAs": org_url},
        "jobLocation": {
            "@type": "Place",
            "name": event.venue_name,
            "address": address,
            "geo": {
                "@type": "GeoCoordinates",
                "latitude": float(event.latitude),
                "longitude": float(event.longitude),
            },
        },
    }


def as_script(data):
    """JSON for a `<script type="application/ld+json">` block: < > & are escaped so text cannot close the tag."""
    text = json.dumps(data, ensure_ascii=False)
    return mark_safe(  # noqa: S308  (JSON with < > & escaped cannot close the script tag)
        text.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    )

"""JobPosting structured data (schema.org JSON-LD) for a live job opening, written only while structured_data in data/jobs.json is true (DRAFT, OFF; legal item 137). A closed, expired or hidden opening, and any opening of a nonprofit that is not approved, has none."""

EMPLOYMENT = {
    "full_time": "FULL_TIME",
    "part_time": "PART_TIME",
    "internship": "INTERN",
    "contract": "CONTRACTOR",
}


def job_posting(job, url, org_url):
    """The markup as a dict, or None while the opening is not live (it must not be advertised)."""
    if not (job.is_live and job.org.is_approved):
        return None
    posting = {
        "@context": "https://schema.org",
        "@type": "JobPosting",
        "title": job.title,
        "description": job.summary,
        "datePosted": job.posted_on.isoformat(),
        "validThrough": f"{job.expires_on.isoformat()}T23:59:59",
        "employmentType": EMPLOYMENT.get(job.kind, "OTHER"),
        "url": url,
        "hiringOrganization": {"@type": "Organization", "name": job.org.name, "sameAs": org_url},
    }
    if job.remote:
        posting["jobLocationType"] = "TELECOMMUTE"
    else:
        address = {"@type": "PostalAddress"}
        if job.city:
            address["addressLocality"] = job.city
        if job.country != "other":
            address["addressCountry"] = job.country
        posting["jobLocation"] = {"@type": "Place", "address": address}
    return posting

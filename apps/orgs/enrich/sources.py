"""The free JSON sources (R3): ProPublica Nonprofit Explorer for a United States EIN (address, NTEE category, revenue) and data.gov.il's register of amutot for an Israeli number (address, goals, field of activity, revenue). Fixed hosts, short timeouts, nothing stored but what `clean` lets through."""

import json
import urllib.error
import urllib.parse
import urllib.request

from . import clean
from .config import USER_AGENT

PROPUBLICA = "https://projects.propublica.org/nonprofits/api/v2/organizations/{ein}.json"
DATAGOV = "https://data.gov.il/api/3/action/datastore_search"
AMUTOT = "be5b7935-3922-45d4-9638-08871b17ec95"
NTEE = {
    "A": "Arts, culture and humanities",
    "B": "Education",
    "C": "Environment",
    "D": "Animal welfare",
    "E": "Health care",
    "F": "Mental health and crisis help",
    "G": "Disease and medical research",
    "H": "Medical research",
    "I": "Crime and legal help",
    "J": "Jobs and employment",
    "K": "Food, farming and nutrition",
    "L": "Housing and shelter",
    "M": "Disaster and emergency relief",
    "N": "Sports and recreation",
    "O": "Youth development",
    "P": "Human services",
    "Q": "International aid and peace",
    "R": "Civil rights and advocacy",
    "S": "Community improvement",
    "T": "Charitable giving",
    "U": "Science and technology",
    "V": "Social science",
    "W": "Public and society benefit",
    "X": "Religion",
    "Y": "Mutual benefit",
    "Z": "Other",
}  # the 26 major groups of the National Taxonomy of Exempt Entities (a public classification)


def _json(url, timeout):
    request = urllib.request.Request(  # noqa: S310
        url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"}
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310  (fixed hosts)
            return json.loads(response.read(2_000_000))
    except (urllib.error.URLError, OSError, ValueError):
        return None


def propublica(ein, timeout=4):
    """{address, programs, revenue} for a United States EIN, {} when ProPublica has no such organization, None when it did not answer. The category (NTEE major group) is shown as the one program line a filing has not given."""
    data = _json(PROPUBLICA.format(ein=urllib.parse.quote(str(ein))), timeout)
    if data is None:
        return None
    org = data.get("organization") or {}
    if not org:
        return {}
    place = ", ".join(p for p in (org.get("city"), org.get("state")) if p)
    street = org.get("address") or ""
    found = {
        "address": ", ".join(p for p in (street, place, (org.get("zipcode") or "")[:5]) if p),
        "revenue": org.get("revenue_amount") or org.get("income_amount") or None,
    }
    group = NTEE.get((org.get("ntee_code") or "")[:1])
    found["programs"] = [group] if group else []
    return found


def amuta(number, timeout=4):
    """{mission, address, programs, revenue} for an Israeli amuta number from data.gov.il, {} when it is not in that list, None when data.gov.il did not answer."""
    query = urllib.parse.urlencode(
        {"resource_id": AMUTOT, "limit": 1, "filters": json.dumps({"מספר עמותה": int(number)})}
    )
    data = _json(f"{DATAGOV}?{query}", timeout)
    if data is None:
        return None
    rows = (data.get("result") or {}).get("records") or []
    if not rows:
        return {}
    row = rows[0]
    street = " ".join(str(row.get(k) or "") for k in ("כתובת - רחוב", "כתובת - מספר דירה")).strip()
    place = str(row.get("כתובת - ישוב") or "").strip()
    programs = [
        clean.text(row.get(k) or "", 100) for k in ("סיווג פעילות ענפי", "תחום פעילות משני")
    ]
    revenue = row.get("מחזור כספי (הכנסות)")
    return {
        "mission": clean.text(row.get("מטרות עמותה") or "", 1000),
        "address": ", ".join(p for p in (street, place) if p),
        "programs": [p for p in dict.fromkeys(programs) if p],
        "revenue": int(revenue) if isinstance(revenue, (int, float)) and revenue > 0 else None,
    }

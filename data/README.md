# Editable data files

JSON the site loads at run time (levels, plans, rewards, badges, causes, check-in evidence). The Dockerfile copies this folder into the image. `nonprofit_door.json` (L8a) is the target day a waiting nonprofit is told. Each file starts with an "_about" line and, when the founder still owns the values, "_status": "DRAFT: founder to confirm". Never put people, secrets or office files here. `external-links.json` and `national-days.json` (R1a) feed the page of other opportunities; each has an `enabled` switch, OFF. `nearme.json` (N1) is the near-me switch and limits; `mascot.json` (TR2) names the guide character and its poses (switch `enabled`; replacing the character: `apps/mascot/README.md`); `places.json` is the ZIP and city points it uses (GeoNames, CC BY 4.0), rebuilt by `scripts/build_places.py`. `data_sources.json` (BVA-13) says where each number of a DRAFT file comes from (owner-set, 3 sources, or ESTIMATED); a new DRAFT file needs an entry there (`docs/DATA-SOURCES.md` is built from it).

`metros.json`, `supply.json` (SU1, DRAFT) hold the launch-metro city groups and the outreach switch, floors, caps and cause words; see `apps/orgs/NOTES.md` "SU1".

`seo.json` (site audit of 2026-12-02) is the switch for the site-wide Organization and WebSite JSON-LD, OFF.

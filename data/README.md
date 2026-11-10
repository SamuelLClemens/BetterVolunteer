# Editable data files

JSON the site loads at run time (levels, plans, rewards, badges, causes, check-in evidence). The Dockerfile copies this folder into the image. `nonprofit_door.json` (L8a) is the target day a waiting nonprofit is told. Each file starts with an "_about" line and, when the founder still owns the values, "_status": "DRAFT: founder to confirm". Never put people, secrets or office files here.

"""The three looks of one screen (slice B6): the made-up member home of a seasoned volunteer, shown at /styleguide/directions/a/, /b/ and /c/ (staff only); every name, place and business here is invented."""

LOOKS = {
    "a": {
        "name": "A. Bright community",
        "summary": "White and warm-grey canvas, teal primary, coral accents, round photos and soft cards.",
        "sheet": "css/look-a.css",
    },
    "b": {
        "name": "B. Premium status",
        "summary": "Light pages with deep navy for the card, level and thank-yous, larger numerals and the fruit colour as accent.",
        "sheet": "css/look-b.css",
    },
    "c": {
        "name": "C. Playful light",
        "summary": "Pastel track colours, larger radii, the logo figure in the header and bold thank-you tiles.",
        "sheet": "css/look-c.css",
    },
}

THANK_YOUS = [
    ("Maple Corner Cafe", "MC", "m1", "A free hot drink with your next day"),
    ("Harbor Cycles", "HC", "m2", "A free bike safety check"),
    ("Juniper Books", "JB", "m3", "A paperback of your choice"),
    ("Lumen Optics", "LO", "m4", "A free eye test, any week"),
    ("Bluebird Bakery", "BB", "m5", "A loaf on the house"),
    ("Northside Gym", "NG", "m6", "A free guest pass"),
]

STEPS = [
    ("Join a first day", True),
    ("Check in with a QR code", True),
    ("Invite a friend to volunteer", False),
]

UPDATES = [
    ("Sam Example thanked you for Saturday.", "2 h ago"),
    ("Riverside Example Food Bank posted a new day.", "Yesterday"),
    ("You reached 300 verified hours.", "3 days ago"),
]

ACCENTS = [
    ("Teal", "teal"),
    ("Coral", "coral"),
    ("Navy", "navy"),
    ("Green", "green"),
    ("Purple", "purple"),
]


def context(look):
    return {
        "look": look,
        "meta": LOOKS[look],
        "looks": LOOKS,
        "thank_yous": THANK_YOUS,
        "steps": STEPS,
        "updates": UPDATES,
        "accents": ACCENTS,
    }

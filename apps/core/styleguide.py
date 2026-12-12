"""Content of the staff-only style guide: token swatches, the measured contrast table, the icon names and the four light/dark, left-to-right/right-to-left panels."""

import re
from functools import lru_cache
from pathlib import Path

from . import colour

SPRITE = Path(__file__).parent / "static" / "core" / "img" / "icons.svg"
SWATCHES = {
    "Brand": [
        "--c-teal", "--c-teal-deep", "--c-pink", "--c-blue", "--c-sky", "--c-ink", "--c-coral",
        "--c-navy", "--c-sand", "--c-green", "--c-purple", "--c-yellow", "--c-orange", "--c-red",
    ],
    "Tracks": [
        "--track-volunteer", "--track-nonprofit", "--track-business",
        "--track-volunteer-text", "--track-nonprofit-text", "--track-business-text",
    ],
    "Theme": [
        "--bg", "--surface", "--surface-2", "--border", "--border-strong", "--text",
        "--text-muted", "--accent", "--accent-text", "--link", "--focus",
    ],
    "Roles (v4)": ["--primary", "--on-primary", "--ink-panel", "--on-ink-panel"],
    "Teal duotone": ["--duo-dark", "--duo-core", "--duo-mid", "--duo-edge"],
}  # fmt: skip
SCRIPTS = [  # specimen lines, one per script the fonts cover
    ("Latin", "en", "Better Volunteer: every verified hour counts"),
    ("Cyrillic", "ru", "Лучший волонтёр: каждый проверенный час важен"),
    ("Hebrew", "he", "עדיף להתנדב: כל שעה מאומתת נחשבת"),
    ("Arabic", "ar", "متطوع أفضل: كل ساعة موثقة تحتسب"),
    ("Devanagari", "hi", "बेहतर स्वयंसेवक: हर सत्यापित घंटा मायने रखता है"),
    ("Chinese (system font)", "zh-Hans", "更好的志愿者：每一个核实的小时都算数"),
]
COPY = {
    "ltr": {
        "title": "Better Volunteer",
        "lead": "Verified hours become purchasing power.",
        "primary": "Join", "outline": "Learn more", "ghost": "Log in", "danger": "Delete",
        "link": "Skip for now", "roles": ["Volunteers", "Nonprofits", "Businesses"],
        "figure": "128", "figure_label": "verified hours", "thermo": "Progress to the next level",
        "tiles": ["My days", "Next up", "Rewards"], "tile_text": "One clear thing per tile.",
        "card": "A card", "card_text": "A surface with a hairline edge and a tone.",
        "summary": "How does it work?", "details": "Volunteer, get verified, get a benefit.",
        "choices": ["Claim", "Donate instead"], "field": "Email address",
        "empty": "No volunteer days yet", "empty_text": "Find a day near you.",
        "sheet_open": "Open the sheet", "sheet_title": "Invite a friend",
        "sheet_text": "A sheet rises from the bottom on phones.", "close": "Close", "caught": "You are caught up",
    },
    "rtl": {
        "title": "עדיף להתנדב",
        "lead": "שעות מאומתות הופכות לכוח קנייה.",
        "primary": "הצטרפות", "outline": "מידע נוסף", "ghost": "כניסה", "danger": "מחיקה",
        "link": "אולי אחר כך", "roles": ["מתנדבים", "עמותות", "עסקים"],
        "figure": "128", "figure_label": "שעות מאומתות", "thermo": "התקדמות לרמה הבאה",
        "tiles": ["הימים שלי", "הבא בתור", "הטבות"], "tile_text": "דבר אחד ברור בכל אריח.",
        "card": "כרטיס", "card_text": "משטח עם קו דק וגוון.",
        "summary": "איך זה עובד?", "details": "מתנדבים, מאומתים, מקבלים הטבה.",
        "choices": ["מימוש", "תרומה במקום"], "field": "כתובת דוא״ל",
        "empty": "אין עדיין ימי התנדבות", "empty_text": "מצאו יום קרוב אליכם.",
        "sheet_open": "פתיחת החלונית", "sheet_title": "הזמנת חבר",
        "sheet_text": "בטלפון החלונית עולה מלמטה.", "close": "סגירה", "caught": "אתם מעודכנים",
    },
}  # fmt: skip

V4 = {  # copy of the BV-UI2 parts (shared parts of the new look), one entry per direction
    "ltr": {
        "heading": "Shared parts of the new look",
        "primary": "Sign up for this day", "secondary": "Learn more", "quiet": "Join",
        "chips": ["This week", "Near me", "Online"], "marks": ["Outdoors", "3 places left"],
        "weekday": "Sat", "day": "14", "month": "Dec", "day_title": "Food bank sorting shift",
        "org": "Riverside Community Pantry", "time": "9:00 to 12:00", "place": "Riverside, 2 km",
        "left": "3 places left",
        "facts": [("calendar", "When", "Saturday, 14 December"), ("map-pin", "Where", "Riverside Community Pantry"), ("people", "Who", "Ages 16 and over")],
        "rows": [("Language", "English"), ("Notifications", "On"), ("Privacy", "")],
        "empty": "No volunteer days yet", "empty_text": "Find a day near you.", "empty_action": "Find a day",
    },
    "rtl": {
        "heading": "החלקים המשותפים של המראה החדש",
        "primary": "הרשמה ליום הזה", "secondary": "מידע נוסף", "quiet": "הצטרפות",
        "chips": ["השבוע", "לידי", "מקוון"], "marks": ["בחוץ", "נותרו 3 מקומות"],
        "weekday": "שבת", "day": "14", "month": "דצמ׳", "day_title": "מיון מזון בבנק המזון",
        "org": "המזנון הקהילתי של הנהר", "time": "9:00 עד 12:00", "place": "ליד הנהר, 2 ק״מ",
        "left": "נותרו 3 מקומות",
        "facts": [("calendar", "מתי", "שבת, 14 בדצמבר"), ("map-pin", "איפה", "המזנון הקהילתי של הנהר"), ("people", "מי", "מגיל 16 ומעלה")],
        "rows": [("שפה", "עברית"), ("התראות", "פעיל"), ("פרטיות", "")],
        "empty": "אין עדיין ימי התנדבות", "empty_text": "מצאו יום קרוב אליכם.", "empty_action": "מצאו יום",
    },
}  # fmt: skip


@lru_cache(maxsize=1)
def icons():
    return tuple(re.findall(r'<symbol id="i-([a-z0-9-]+)"', SPRITE.read_text()))


def swatches():
    light, dark = colour.theme_colours("light"), colour.theme_colours("dark")
    return [
        (group, [(name, light[name], dark[name]) for name in names])
        for group, names in SWATCHES.items()
    ]


def contrast_tables():
    return [
        (theme, [(a, b, round(ratio, 2), floor, ratio >= floor) for a, b, ratio, floor in rows])
        for theme in ("light", "dark")
        for rows in [colour.report(theme)]
    ]


def panels():
    """The same parts four times: light and dark, left-to-right and right-to-left."""
    return [
        {
            "id": f"{scheme}-{direction}",
            "scheme": scheme,
            "dir": direction,
            "lang": "en" if direction == "ltr" else "he",
            "label": f"{scheme.title()}, {'left-to-right' if direction == 'ltr' else 'right-to-left'}",
            "copy": {**COPY[direction], "v4": V4[direction]},
            # TR1: each track's parts, labelled with the page's own words for volunteers, nonprofits, businesses
            "tracks": list(zip(colour.TRACKS, COPY[direction]["roles"], strict=True)),
        }
        for direction in ("ltr", "rtl")
        for scheme in ("light", "dark")
    ]

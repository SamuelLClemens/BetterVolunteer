"""Settings shared by every environment; secrets and host names come from environment variables."""

import os
from pathlib import Path

import dj_database_url
from django.utils.csp import CSP

from apps.core.staticheaders import add_headers as add_static_headers

BASE_DIR = Path(__file__).resolve().parent.parent.parent

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")
# Retired keys, comma-separated, most recent first. Signatures and authenticator-app secrets made under them still verify and decrypt
# (apps/accounts/crypto.py), so DJANGO_SECRET_KEY can change without locking anyone out. Empty until a rotation; the deploy does not pass it yet (docs/OPS.md, Data safety).
SECRET_KEY_FALLBACKS = [
    key.strip()
    for key in os.environ.get("DJANGO_SECRET_KEY_FALLBACKS", "").split(",")
    if key.strip()
]
DEBUG = False
ALLOWED_HOSTS = [h.strip() for h in os.environ.get("DJANGO_ALLOWED_HOSTS", "").split(",") if h]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",  # allauth's passkey list shows "last used 2 days ago"
    "apps.core",
    "apps.accounts",  # before allauth, so our templates override its own
    "allauth",
    "allauth.account",
    "allauth.mfa",
    "apps.home",
    "apps.pages",
    "apps.events",
    "apps.orgs",
    "apps.hours",
    "apps.checkin",
    "apps.levels",
    "apps.audience",  # PV1: who sees what (one rule, can_see), connections and their named lists
    "apps.profiles",
    "apps.professional",
    "apps.credentials",  # PS1: signed Open Badges 3.0 credentials, per country (all OFF: data/credentials.json)
    "apps.talent",  # TL1: talent search for employers and nonprofits (both switches OFF)
    "apps.ratings",
    "apps.rewards",
    "apps.sponsors",
    "apps.social",
    "apps.notify",
    "apps.media",
    "apps.safety",
    "apps.waitlist",
    "apps.external",  # R1b: days listed from organisations' own calendars (OFF: data/external_feeds.json)
    "apps.messaging",  # M2: messages between members, silent block (OFF: data/messaging.json)
    "apps.jobs",  # J1: job openings at nonprofits, applications link out (OFF: data/jobs.json)
    "apps.nearme",  # N1: find nonprofits by cause and distance (OFF: data/nearme.json)
    "apps.countrysplit",  # CS3: the Israeli data split tooling and its redirect switch (OFF: data/countrysplit.json)
    "apps.proposals",  # EV1: member and business day proposals hosted by a claimed nonprofit (OFF: data/proposals.json)
    "apps.responses",  # N1: inbox of unanswered sign-ups, the nudge and the reply-time median (public badge OFF: data/responses.json)
    "apps.volunteers",  # NP2: the volunteer list, reliability, the waiting list of a full day (notes OFF: data/volunteers.json)
    "apps.measures",  # ME1: the staff measures page, staff only (OFF: data/measures.json)
    "apps.quests",  # GM1: quests, the cause passport, the monthly rhythm, the level-up moment (data/quests.json)
    "apps.mascot",  # TR2: the guide character as a replaceable kit (static/brand/mascot/, data/mascot.json, {% mascot %})
    "apps.benefits",  # G4a, G5: offer inventory, allocation and the append-only ledger (OFF: data/benefits.json)
    "apps.bizpage",  # BZ1: the business page, directory, badge tiers and window sticker (OFF: data/business_page.json)
    "apps.giving",  # BZ4: business giving pledges, the audience rule and staff approval (OFF: data/giving.json)
    "apps.company",  # BZ2: company volunteering by work email domain, team days and volunteer grants (OFF: data/company.json)
    "apps.gethelp",  # NP3: the services a nonprofit lists and the Get help search by need (OFF: data/gethelp.json)
    "apps.crews",  # SO1: crews that sign up for a day together with held places, and bring a buddy (OFF: data/crews.json)
    "apps.socials",  # SO3: after-good socials a partner business hosts for the people of a day (OFF: data/socials.json)
    "apps.belonging",  # SO2: recaps, kudos, day chat, follows and the calm list (OFF: data/belonging.json)
    "apps.waivers",  # C14: a nonprofit's waiver versions that a day can require (OFF: data/waivers.json)
    "apps.identity",  # ID1: identity and age checks through a provider or in person (OFF: BV_IDENTITY_PROVIDER unset, data/identity.json)
    "apps.memories",  # JR1: the journal and photos (OFF: data/memories.json)
]

MIDDLEWARE = [
    "apps.core.middleware.RunAppRedirect",  # L4: the temporary run.app address sends visitors to the main address
    "apps.core.crawlers.BlockedCrawlerMiddleware",  # a crawler that ignores robots.txt answers 403 before any database use
    "apps.core.heavy.HeavyVisitorMiddleware",  # BV-CHEAP: too many register pages answer 429 before any database use
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "apps.core.compress.GuardedGZipMiddleware",  # package C: public pages for visitors with no session only
    "django.middleware.csp.ContentSecurityPolicyMiddleware",
    "apps.core.middleware.PermissionsPolicyMiddleware",
    "apps.core.analytics.CounterMiddleware",  # the visit counter: fixed public pages only, one more address in their policy
    "apps.media.middleware.BodyLimitMiddleware",  # E1b: no body over 11 MB is read
    "django.contrib.sessions.middleware.SessionMiddleware",
    "apps.core.middleware.LiveLocaleMiddleware",  # L5a: Django's, but a language is guessed only if it is live
    "apps.core.middleware.MarketMiddleware",  # L5a: Vary by market, noindex for a draft language
    "apps.core.instance.InstanceCountryMiddleware",  # CS1: with BV_COUNTRY set, another country's objects answer 404
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "allauth.account.middleware.AccountMiddleware",
    "apps.checkin.kiosk.KioskLockMiddleware",  # P2: a table screen's session may use only the table screen
    "apps.accounts.middleware.RecentSignInMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "builtins": ["apps.core.templatetags.datewords"],
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "apps.core.context.shell",
                "apps.orgs.context.my_organizations",
                "apps.notify.context.unread",
                "apps.messaging.context.unread",
                "apps.pages.context.other_opportunities",
                "apps.pages.context.open_pages",
            ],
        },
    },
]

DATABASES = {"default": dj_database_url.config(default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}")}
# One store for allauth's rate limits and locks that every Cloud Run instance shares: a table in the main database. Without it each
# instance counts alone (the default cache lives in one process), so the limits multiply with the instances. The table is made by
# `manage.py createcachetable` after `migrate` (the deploy job and scripts/dev.sh run it; the test runner makes it by itself).
# Django culls a third of the rows at random once a table passes MAX_ENTRIES (default 300), which would drop live counters.
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.db.DatabaseCache",
        "LOCATION": "bv_cache",
        "OPTIONS": {"MAX_ENTRIES": 10000},
    },
    # BV-CHEAP: in this process's memory on purpose, so a crawler's visits never wake the database (apps/core/heavy.py, apps/orgs/pagecache.py).
    "counters": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "counters",
        "OPTIONS": {"MAX_ENTRIES": 20000},
    },
    "pages": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "pages",
        "OPTIONS": {"MAX_ENTRIES": 200},
    },
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
AUTH_USER_MODEL = "accounts.User"
AUTHENTICATION_BACKENDS = [
    "django.contrib.auth.backends.ModelBackend",
    "allauth.account.auth_backends.AuthenticationBackend",
]
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Languages: English is the source; Hebrew and Arabic are right-to-left. Recipe in CLAUDE.md.
LANGUAGE_CODE = "en"
LANGUAGES = [
    ("en", "English"),
    ("he", "Hebrew"),
    ("ar", "Arabic"),
    ("ru", "Russian"),
    ("es", "Spanish"),
    ("fr", "French"),
    ("pt-br", "Portuguese (Brazil)"),
    ("de", "German"),
    ("zh-hans", "Chinese (Simplified)"),
    ("hi", "Hindi"),
    ("vi", "Vietnamese"),
    ("tl", "Tagalog"),
    ("ko", "Korean"),
    ("uk", "Ukrainian"),
    ("am", "Amharic"),
]
# Django has no entry for Tagalog or Amharic: without one `get_language_info` fails for them (BV-LANG2, 2026-12-20).
# Tagalog is "tl" (the address /tl/, Open Graph tl_PH); Amharic is "am". Both read left to right.
from django.conf import locale as _django_locale  # noqa: E402

_django_locale.LANG_INFO.update(
    {
        "tl": {"bidi": False, "code": "tl", "name": "Tagalog", "name_local": "Tagalog"},
        "am": {"bidi": False, "code": "am", "name": "Amharic", "name_local": "አማርኛ"},
    }
)
USE_I18N = True
# Date formats Django lacks or gets wrong (tl, am, ru, uk) and the date words of tl and am, which Django does not ship (BV-LANG4).
FORMAT_MODULE_PATH = ["config.formats"]
LOCALE_PATHS = [BASE_DIR / "config" / "locale"]
USE_TZ = True
TIME_ZONE = "UTC"

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]

# Security headers for every environment; production adds the HTTPS-only settings in prod.py.
SECURE_CSP = {
    "default-src": [CSP.SELF],
    "script-src": [CSP.SELF],
    "style-src": [CSP.SELF],
    "img-src": [CSP.SELF, "data:"],
    "font-src": [CSP.SELF],
    "connect-src": [CSP.SELF],
    "object-src": [CSP.NONE],
    "base-uri": [CSP.SELF],
    "form-action": [CSP.SELF],
    "frame-ancestors": [CSP.NONE],
}
PERMISSIONS_POLICY = "geolocation=(self), camera=(), microphone=(), payment=(), usb=()"

# Map (slice C5): OpenFreeMap vector tiles, no key. Only the opportunities page may contact this host (apps/events/views.py).
MAP_TILES_ORIGIN = "https://tiles.openfreemap.org"
MAP_STYLE_URL = f"{MAP_TILES_ORIGIN}/styles/liberty"
X_FRAME_OPTIONS = "DENY"
SECURE_REFERRER_POLICY = "same-origin"
SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin"
CROSS_ORIGIN_RESOURCE_POLICY = "same-origin"  # set by PermissionsPolicyMiddleware; the framed widget and badge send cross-origin
WHITENOISE_ADD_HEADERS_FUNCTION = add_static_headers  # the same value on static files, which WhiteNoise serves ahead of that middleware

# Accounts (slice C1): no passwords; people sign in with a passkey or an emailed link or code (django-allauth).
LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "home:index"
LOGOUT_REDIRECT_URL = "pages:home"
ACCOUNT_ADAPTER = "apps.accounts.adapter.AccountAdapter"
ACCOUNT_LOGIN_METHODS = {"email"}
ACCOUNT_SIGNUP_FIELDS = ["email*"]
ACCOUNT_SIGNUP_FORM_CLASS = "apps.accounts.forms.JoinFields"  # 18+ confirmation and the door
ACCOUNT_USER_MODEL_USERNAME_FIELD = None
ACCOUNT_EMAIL_VERIFICATION = "mandatory"
ACCOUNT_EMAIL_VERIFICATION_BY_CODE_ENABLED = True
ACCOUNT_EMAIL_VERIFICATION_BY_CODE_TIMEOUT = 600
ACCOUNT_LOGIN_BY_CODE_ENABLED = True
ACCOUNT_LOGIN_BY_CODE_TIMEOUT = 600
# By default allauth emails "no account for this address" to anyone who asks for a sign-in code, so one visitor can spend the day's
# email quota (Resend Free: 100 a day, shared with Mekong) and block sign-in for everyone. An unknown address gets the same
# screens as a real one and no email at all.
ACCOUNT_EMAIL_UNKNOWN_ACCOUNTS = False
ACCOUNT_SESSION_REMEMBER = True
ACCOUNT_EMAIL_SUBJECT_PREFIX = "[Better Volunteer] "
MFA_ADAPTER = "apps.accounts.adapter.MfaAdapter"
# Passkeys sign in by themselves; an authenticator app (with recovery codes) is an extra step after the emailed link or code.
MFA_SUPPORTED_TYPES = ["webauthn", "totp", "recovery_codes"]
MFA_TOTP_ISSUER = "Better Volunteer"
# WebAuthn relying party ID: passkeys belong to this name, whichever host served the page (None: the request's host, for development).
WEBAUTHN_RP_ID = os.environ.get("BV_WEBAUTHN_RP_ID") or None
# The instance's own host (slice CS2): the address of its canonical links, emailed links and run.app redirect. Unset, those follow WEBAUTHN_RP_ID,
# which is bettervolunteer.org for the United States. The Israeli instance sets il.bettervolunteer.org here and keeps the passkey ID above,
# so passkeys made on either host work on both (docs/MASTER-PLAN.md 6.4).
SITE_HOST = os.environ.get("BV_SITE_HOST", "").strip().lower() or None
MFA_PASSKEY_LOGIN_ENABLED = True
MFA_PASSKEY_SIGNUP_ENABLED = True
# Deleting an account needs a sign-in from the last few minutes (apps/accounts/services.py).
RECENT_SIGN_IN_SECONDS = 300
# Adding or removing a passkey or the authenticator app, or showing recovery codes, needs a sign-in from the last quarter hour.
SECURITY_CHANGE_SIGN_IN_SECONDS = 900
# allauth's own check on those pages (default five minutes) sends people to a password page nobody here can use.
# Set just above ours, our check (log in again with a link) always comes first (apps/accounts/middleware.py).
ACCOUNT_REAUTHENTICATION_TIMEOUT = SECURITY_CHANGE_SIGN_IN_SECONDS + 60
# Instance mode (slice CS1, docs/MASTER-PLAN.md 6.1): "US" or "IL" makes this deploy one country's instance (apps/core/instance.py); unset keeps both markets. The Israeli leg of deploy.yml sets IL (slice CS2); the United States leg leaves it unset until CS3 has copied the Israeli rows out.
BV_COUNTRY = os.environ.get("BV_COUNTRY", "").strip().upper()
if BV_COUNTRY not in ("", "US", "IL"):
    raise ValueError("BV_COUNTRY must be empty, US or IL")
# Pilot: only invited email addresses may join (apps/accounts/services.py). Set to 0 to open sign-up.
INVITE_ONLY = os.environ.get("BV_INVITE_ONLY", "1") != "0"
# Nonprofits may join ahead of volunteers (slice L8a, docs/LAUNCH.md D5; legal item 55). OFF unless this is exactly "1": the Join page of the nonprofit door
# then accepts any address while INVITE_ONLY is on. A registration still waits for staff approval. The deploy passes it from the repository variable NONPROFIT_OPEN.
NONPROFIT_OPEN = os.environ.get("BV_NONPROFIT_OPEN", "0") == "1"
# A nonprofit's team may download its verified hours, with display names, as a CSV (slice L8b; legal item 13). ON by default since the owner's decision of 2026-11-17; set BV_HOURS_REPORT to 0 to turn it off.
HOURS_REPORT_OPEN = os.environ.get("BV_HOURS_REPORT", "1") == "1"
# How long one server keeps the launch gate counts (apps/core/launch.py), so that a visitor's page does not wake the database for them; 0 reads them every time (the tests).
LAUNCH_GATE_SECONDS = int(os.environ.get("BV_LAUNCH_GATE_SECONDS", "60"))
# BV-CHEAP: how long an unclaimed nonprofit page is kept in memory; register pages one visitor (an hour) and all declared bots (a day) may open; BOT_PAGES_PER_DAY (BV-CRAWL2, DRAFT) is the declared bots' shared allowance for pages of any kind. Each process counts alone and starts from zero on a restart, so the site's real total is a number times the processes running (at least). 0 turns each off.
REGISTER_PAGE_SECONDS = int(os.environ.get("BV_REGISTER_PAGE_SECONDS", "300"))
REGISTER_HITS_PER_HOUR = int(os.environ.get("BV_REGISTER_HITS_PER_HOUR", "100"))
REGISTER_BOT_HITS_PER_DAY = int(os.environ.get("BV_REGISTER_BOT_HITS_PER_DAY", "200"))
BOT_PAGES_PER_DAY = int(os.environ.get("BV_BOT_PAGES_PER_DAY", "1000"))
# Countries whose official nonprofit register is checked at registration (apps/orgs/registry). Remove one to switch its lookups off.
REGISTRY_COUNTRIES = [
    code.strip().upper()
    for code in os.environ.get("BV_REGISTRY_COUNTRIES", "US,IL").split(",")
    if code.strip()
]
# One sending domain; an instance's sender name names its country (slice CS2). Unset BV_COUNTRY keeps today's plain name.
SENDER_NAME = {"US": "Better Volunteer US", "IL": "Better Volunteer Israel"}.get(
    BV_COUNTRY, "Better Volunteer"
)
DEFAULT_FROM_EMAIL = os.environ.get(
    "DJANGO_DEFAULT_FROM_EMAIL", f"{SENDER_NAME} <noreply@bettervolunteer.org>"
)

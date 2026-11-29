# Notes: the journal and photos (slice JR1)

Built 2026-11-30 by a build session (Sonnet, chosen by the owner). All parts ship OFF behind switches in `data/memories.json` (DRAFT); the sandbox forces four ON in `data/sandbox/overrides.json`.

## What it does
- `models.py`: `Entry` (a `Shared` model: audience and lists from PV1; `photos_agreed`; `hidden_at`), `Photo` (a row tying an `apps.media` image to an entry), `NoPhotos` (our team's mark on a day), `EntryReport`.
- `services.py` holds every decision: create (Only me), update, delete (files removed), add and remove a photo, share. The pages only call it.
- `rules.py`: which days a member may tie an entry to (their verified hours), which days refuse photos, who may see an entry, and the rule `apps.media` asks before it serves a journal image to someone else.
- `access.py`: switch, signed-in, not a minor. `config.py`: reads `data/memories.json` once; a file that cannot be read keeps every switch off.

## Decisions
- Sharing follows PV1. A new entry is Only me. The audience form is the PV1 one (`profiles/_audience_form.html`), so Only me, chosen lists, connections and everyone behave as elsewhere. A minor and an adult never see each other's entries (`access.same_class`).
- Photos: `apps.media.accept` re-encodes to JPEG, so no location, camera or time data is stored. A photo is served to another member only when the entry is shared with them, the author ticked "Everyone shown agreed", the day does not refuse photos and the photos and sharing switches are on. Journal photos are capped additively in `data/media.json` (`journal_live_per_owner` 200).
- "No photos": two sources, a DRAFT cause list (`no_photo_causes`: children, health, housing; item 330) and an admin-only `NoPhotos` mark that our team puts on a day. It is refused on every path: adding a photo, tying an entry that has photos to such a day, sharing an entry whose day refuses photos, and fetching the file.
- Ties: only to a day or nonprofit where the member has verified hours (`HourEntry` status verified). This keeps strangers' days out of a journal.
- Reporting: a reader reports the words of a shared entry with the reasons and the daily limit of `data/safety.json`; staff read it in the admin and hide the entry or mark it reviewed (`moderation.py`). A photo is reported through `safety:report_image`. The author is told nothing.
- Hiding: a hidden entry shows only to its author, who sees a notice and may delete it. It is out of the calm list, the shared page and the photo rule.
- One year ago today: `year_ago.py`; on 29 February it shows 28 February of the year before; on 28 February after a leap year it shows 29 February too. It shows only the member's own entries.
- Download my data: `export.py` (entries and the reports the member sent); entries are deleted with the account (a cascade), and the image files go with their `Image` rows (the owner cascade and `apps/media/signals.py`). Not tested end to end for a journal photo.

## Out of scope, and why
- No crew tie: an entry is not tied to a crew (SO1); that is a later slice.
- No photo in the seed: the seed adds three entries and a No photos day but no image, so a test person's file never looks like a real photo. Add one in the sandbox (docs/TESTING.md, JR1 step 4).
- Not built: photos in a recap (the recap stays words), a public page for an entry, comments or likes, a menu item.

## The seed (`apps/sandbox/seeds/s80_memories.py`)
- Remy Recap: three entries on "Evening coat sort" (Only me, connections, a year ago). Ines Ortiz and Cleo Crew are Remy's connections and see the connections entry in `/calm/`; only Cleo can sign in (Ines is in `EXTRAS`, and an SO2 test says she is not in `PEOPLE`).
- "Quiet room tidy": a second day with a `NoPhotos` mark. Its verified hour and sign-up belong to Ada Closet, not Remy, because the SO2 seed test needs Remy, Ines and Omar to hold exactly 180 verified minutes and nobody else to hold hours on "Evening coat sort" and "Closet open house".

## The calm list
- `apps/belonging/calm.py` has `_connections_memories`: a connection's shared entry appears while `sharing_enabled` is on, whatever `recaps_enabled` says. It shows the first `calm_snippet_chars` (100) characters and a link to the entry's own page. Strings "A connection's memory" and "%(name)s shared a memory: %(snippet)s" are Hebrew-filled in `apps/belonging/locale/he`.

## Tests
- `uv run pytest apps/memories` (about 90 tests): services, sharing (PV1 audiences against four viewers), views, the year-ago and calm sources, reporting, moderation, export.
- The JR1 row's test: a new entry is Only me; sharing follows PV1; a shared photo carries no location data (the stored bytes are checked for EXIF); a No-photos day refuses photos on every path.

## Open
- Hebrew gap outside this slice: the audience choice on an entry page draws strings of PV1 that have no Hebrew yet (`apps/audience` and `apps/profiles` catalogues: "Chosen connections", "Nobody else.", "Everyone you are connected with.", "Anyone with your link, signed in or not.", "You have no lists yet.", "Make a list"). Not filled here (other slices own those catalogues); a Hebrew reader should fill them.
- Legal: item 150 (a) to (c) and 330 to 336 in docs/PLAN.md. The Hebrew words in `apps/memories/locale/he` need a Hebrew reader; other languages are untranslated (they fall back to English).

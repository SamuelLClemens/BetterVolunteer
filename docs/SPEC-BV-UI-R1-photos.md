# Spec: BV-UI-R1, faces and warmth below the Home hero (decided 2026-12-20, spec only, no code yet)

## Decision (owner, 2026-12-20)
- Source: the mascot poses already licensed, and nothing else. No new photo licence, no nonprofit uploads, no stock set. Claude gives no legal advice; this option adds no new licence question.
- Scope now: this spec only. Build waits for the owner's sign-off on it.
- Kept: the crowd hero and the logo stay unchanged (brand non-negotiables). Nothing is added inside or above the hero.
- Reopen: nonprofit-supplied photos or a licensed set stay possible later; they are the owner's call and need a licence the owner chooses.

## Problem (round-two audit R1)
Home has no human warmth below the hero: the page is cards and icons. The leaders open on a face. With mascot poses only, the aim is warmth and a clear "who this is for" cue, not a claim of real people.

## What exists
- `{% mascot "pose" %}` (`apps/mascot/templatetags/mascot.py`) is the only way a page places a pose. Poses in use: wave, point, cheer, think. It returns nothing while the kit is off or lacks the pose.
- Home already shows `wave` in the "A new way to volunteer" head.

## Proposed slice (when signed off)
1. Place one pose per door card on Home ("Volunteers", "Nonprofits", "Businesses"), small, beside the door title, through `{% mascot %}` only.
2. No new image files, no new host, no new data.
3. Decorative: empty alt text is already the tag's behaviour for the guide; keep the door link text as the accessible name.
4. Motion stays off under reduced motion (already guarded in `mascot.css`).

## Edge cases to prove
- Kit off or pose missing: the card renders exactly as today, no gap.
- Hebrew and Arabic: pose mirrored by the tag, sits on the start side of the title.
- 375 px: no sideways scroll, door text not pushed below the first tap target; tap size at least 44 px.
- Slow connection: images carry width and height, no layout shift (measure before and after, median of 3).
- Dark and light themes: the pose reads on both card backgrounds.
- Page weight: no added bytes beyond poses already cached on Home; state the figure.

## Done when
- Home first two screens at 375 and 1440 px, English and Hebrew, show the poses with 0 sideways scroll, 0 new small taps, layout shift unchanged, and `scripts/check.py` plus the full `pytest` pass.

## Open for the owner
- Is one pose per door right, or only on the Volunteers door?
- Any pose the owner wants kept off Home?

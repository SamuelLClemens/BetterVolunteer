# apps/media notes: what earlier slices left for the next one

Moved out of `docs/HANDOFF.md` on 2026-11-05 so that no session reads it at start. Open this file when a slice changes this feature, and add the notes for a new slice here, never to HANDOFF. Contract and recipes: `README.md`.

## Shipped
- E1 (media plumbing, the safe image store: `apps/media`, additive `media/0001`, one new table; PR 72, merged 2026-11-04, e32eeb5; the private bucket and the production switch are live since 2026-11-04, see the go-live track and docs/OPS.md, Image bucket)

## Carried
- Carried from E1 (`apps/media`, README; `data/media.json` DRAFT: 6 images kept and 20 sent in 24 hours per member; legal item 36; additive `media/0001`: `Image`): plumbing only, no upload page. `services.accept(owner, upload, kind)`, `remove`, `open`, `find`; at most 10 MB read, type from the bytes (JPEG, PNG, WebP; never the name or SVG), pixel limits 8 M (40 M for a plain JPEG; memory peaked near 270 MB on the worst allowed file, the server has 512 MiB), first frame only, re-encoded to a JPEG of at most 2048 px with no EXIF, profile or comments, stored as `images/<32 hex>.jpg` in `STORAGES["images"]` (a folder in dev and tests; production has the private bucket since 2026-11-04, see the go-live track). `/images/<key>/` (`media:image`, no language prefix) streams through our domain, owner only and the same 404 for everyone else unless `visibility.register(kind, rule)` was called (none yet); removing keeps the row and deletes the file after commit, account deletion deletes the files, the export lists kind, size, created and removed. `.gitignore` had `media/`, which hid `apps/media`; it is `/media/` now. STILL NEEDED: E1b and AV1, see Carried from E3a. The queue in `docs/SPRINT.md` still lists E1 after P1 to P3 and B6 and is not edited: the owner decides the order. Strings stay English outside T1.

## See also
- `apps/profiles/NOTES.md`: E1b (photo and banner crop pages, `crop.py`, `BodyLimitMiddleware`).
- `apps/safety/NOTES.md`: E3a (a hidden image is the owner's alone: `media.visibility.allowed`).

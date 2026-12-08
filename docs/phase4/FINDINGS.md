# Phase 4: draw and edit timbers in the bent elevation

## What it does

- **The frame is a document** of wall/bent frames, timbers and joints (`persistence/document.py`). The server
  holds it and saves it atomically after every edit, so the carpenter never sees a file. The compas model is
  rebuilt from the document on each change (`kernel/model.py`).
- **Drawing happens in a wall elevation.** Pick *Draw timber*, then click the start and the end. Points snap to
  a timber end within 12 px on screen, otherwise to the 50 mm framing-floor grid in that wall's plane. While
  you draw, the status line shows the length and what the point snapped to. Esc stops.
- **Editing:** with *Select*, click a timber. In a wall view, its ends get square handles; drag one to move that
  end, with the same snapping. Section buttons set the selected timber and the next one drawn. *Delete* or the
  Delete key removes the timber, and any joint that used it.
- **Joints stay attached to their timbers.** The Model B corner joint is part of the document. Every edit
  re-solves it, so lengthening B1 keeps the joint. Moving B1 out of the corner turns all three corner timbers
  red, with the reason on the status line. Nothing fails silently (C40).
- Names are automatic: vertical timbers are P1, P2 and so on, everything else B1, B2 and so on. A member's
  id is never reused, because joints refer to it.

## Evidence

`draw_session.cjs` runs a real drawing session in the browser against a fresh Model B document
(`evidence/1`–`7`):
1. Draw a post at 3000 mm. The clicks were a few pixels off, and it landed exactly on (3000, 0)–(3000, 2400).
2. Draw a brace from P1 at 1600 mm to the plate's underside at 900 mm: 1204 mm, as the status line showed while
   drawing.
3. Select B1 and drag its end from 3000 to 3600 mm. The corner joint still holds.
4. Set the brace to 150 × 100.
5. Draw a stray timber and delete it with the Delete key.

The saved document matched every step. There were no console errors.

Tests (`backend/tests/test_api.py`, 165 in the suite):
- The Model B *document* exports the golden BTLx byte for byte, so the drawing path equals the fixture path.
- Drawing saves, and reopening the store gives the same frame.
- Two timbers drawn end to end both get their overlay. `match_part` now matches the part's midpoint on the
  drawn segment, not the infinite line.
- Moving a timber out of its joint goes red and doesn't crash. A section change keeps the joint.
- Delete drops the joint, and ids aren't reused.
- Bad input (too short, no section, off the site, not a point, unknown id) is refused with nothing saved.
- The document round-trips through JSON, and an unknown schema is refused.

## Decisions taken (tell me to change any)

- **Sections are "depth in the wall × thickness"** (C81). compas lays a timber's *height* across the centreline
  in the vertical plane for anything not vertical, so depth = height and thickness = width. For a **vertical**
  post compas puts height along world X instead. So a non-square post faces one way in wall X and the other way
  in wall Y. That gets settled with roles, in phase 5.
- **Our own document JSON, not compas's save format** (C82). The document is the truth, the model is derived,
  and the tolerance problem from C20 doesn't come up.
- New timbers carry **no joints**. Where they meet another timber they simply overlap, until phase 5 offers
  joint candidates.

## Shortcuts (marked in code)

- A fixed list of sections, until stock comes from the library.
- The wall frames come from the Model B fixture. There's no "new bent" tool yet.
- One schema version and no migrations yet.
- The dev server opens `~/.oakframe/frame.json`, starting it as Model B: `python tools/serve.py [path]`.

## Not in this phase

Joint candidates and the joint picker (phase 5), roles, adding new bents, undo, and click-to-orbit (dropped at
your request).

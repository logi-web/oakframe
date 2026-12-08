# Wireframe rework: findings

Design: `docs/superpowers/specs/2026-12-08-wireframe-design.md`. Evidence: `evidence/*.png`, made by `session.cjs` on a fresh Model B document.

| Step | What the screenshot shows | Checked |
|---|---|---|
| 1 | Model B as nodes N1–N4 joined by centrelines, no sizes shown | |
| 2 | Drawing a brace: starts on P1 600 below N1, snaps to B1 600 along | status "849 mm, to B1, 600 mm along" |
| 3 | Br1 selected: panel shows brace, 150 × 100, drop 600 🔒, run 600, angle 45; drop/run/angle and length drawn on the frame | 849 = √(600² + 600²) |
| 4 | Angle typed 60 with drop locked: run follows to 346.4 | 600 / tan 60° = 346.4; length 693 |
| 5 | Run locked, drop typed 800: run stays, angle follows | length 872 = √(800² + 346.4²) |
| 6 | P1 thickness typed 250 | joint still holds (not red) |
| 7 | 3D view: wireframe nodes over the timbers, P1 length 2500 | |

Backend: 182 tests pass, including the golden-file equality of the Model B document and of a migrated schema 1 file.
Console errors during the session: none.

Not done: the brace has no joint to the post and beam yet (phase 5 candidates); node drag in the UI was not in the scripted session (covered by API tests).

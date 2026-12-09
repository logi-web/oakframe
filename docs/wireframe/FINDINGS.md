# Wireframe rework: findings

Design: `docs/superpowers/specs/2026-12-08-wireframe-design.md`. Evidence: `evidence/*.png`, made by `session.cjs` on a fresh Model B document.

| Step | What the screenshot shows | Checked |
|---|---|---|
| 0 | View buttons: six standard views (Front, Back, Left, Right, Top, Bottom) as cube icons, and 3D | |
| 1 | Front view: Model B as nodes N1–N4 joined by centrelines, no sizes shown | |
| 2 | Drawing a brace: starts on P1 600 below N1, snaps to B1 600 along | status "849 mm, to B1, 600 mm along" |
| 3 | Br1 selected: panel shows brace, 150 × 100, drop 600 🔒, run 600, angle 45; drop/run/angle and length drawn on the frame | 849 = √(600² + 600²) |
| 4 | Angle typed 60 with drop locked: run follows to 346.4 | 600 / tan 60° = 346.4; length 693 |
| 5 | Run locked, drop typed 800: run stays, angle follows | length 872 = √(800² + 346.4²) |
| 6 | P1 thickness typed 250 | joint still holds (not red) |
| 6b | B1 length typed 3500: the open end N3 goes out, the corner N1 stays, joint still holds | B1 end at x = 3500 |
| 6c | Measure tool: N2 to N1 measures 2500 | |
| 6d | Distance typed 2700: N1 rises, the plates stay level and rise with it, the brace keeps its drop | B1 and B2 at z 2700 |
| 6e | A rafter drawn from B1 at 35°, pitch typed 45 with run locked: rise follows to 1000; its end on B1 stays, the free end moves | rise = run · tan 45° |
| 7 | Top view: a tie drawn from N3 to N4. The first click on N3 put the drawing plane at the plates' height, and the tie joined the existing nodes | N3, N4 not duplicated |
| 9 | An old frame with P1 40 mm off plumb: P1 red, with a Straighten vertical button | |
| 10 | Straightened: the foot moved under the corner (3 timbers meet there, 1 at the foot); P1 plumb, 2500 long, not red | |
| 8 | 3D view: wireframe nodes over the timbers | |

Backend: 182 tests pass, including the golden-file equality of the Model B document and of a migrated schema 1 file.
Console errors during the session: none.

Review (fresh eyes, 6 findings) fixed: a dragged node no longer snaps onto another (the backend would not merge them); a centreline snap that lands on an existing node uses it; the nearest timber wins a snap; the panel keeps the focused box across a save; boxes save on Enter or leaving them, not on each spinner step; 3D labels sized by view depth; the wall grid's GPU memory is freed on view change.

Drawing plane: a flat view fixes the plane's direction. Its depth starts at the origin and moves to the first node or timber clicked (or the node grabbed), so the back wall is drawn by clicking on it. Where nodes overlap on screen, the nearer one wins.

Cut length shown in the panel equals the BTLx Part Length: P1 2550 for 2500 c–c, plates 3100 for 3000 (golden file), B1 3600 after typing 3500.

Not done: the brace has no joint to the post and beam yet (phase 5 candidates); node drag in the UI was not in the scripted session (covered by API tests).

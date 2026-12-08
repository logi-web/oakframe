# Phase 1: headless export of B1, B2, P1

**Result:** Model B exports headless as valid BTLx 2.0.0, and an independent viewer reads and draws it.
**Ready for your review** before it becomes the first golden file (C0).

## What was built

| Piece | File |
|---|---|
| The corner as **one** three-member joint, `CornerTenonThroughLap` (P1, B1, B2). compas allows one joint per element pair (`model.py:400-403`), so the node can't be stock pairwise joints. It reuses compas's own `LLapJoint` and `TTenonMortiseJoint` as helpers, sets the lap's top plate from the joint's `top_plate` (C44), and records all 7 features in `self.features` (C77). | `backend/src/oakframe/kernel/corner.py` |
| Model B fixture, with **FIXTURE ONLY** joint values: B2 on top, square tenon ⅓ of the post width, centred, through B1's half and 50 mm into B2's | `backend/tests/fixtures/model_b/build.py` |
| Canonical form: time, machine and GUIDs replaced by fixed, still-valid values (C33) | `backend/src/oakframe/export/canonical.py` |
| Geometry shims, each with a canary (C41) | `backend/src/oakframe/kernel/shims/` |
| Tests | `backend/tests/test_model_b.py`, `test_shims.py` |

## Processings exported

| Member | Processing | Face (read back) | Where | Key values |
|---|---|---|---|---|
| P1 | Tenon | inside of wall Y (RS3) | head | 66.7 × 66.7 square, 150 long, StartDepth 66.7 (centred) |
| B1 | Lap | top | corner end | 200 × 200, depth 100 |
| B1 | JackRafterCut | bed (RS1) | corner end | square end, flush with outside of wall Y |
| B1 | Mortise | bed | corner end | 66.7 square, depth 100 (through B1's half) |
| B2 | Lap | bed | corner end | 200 × 200, depth 100 |
| B2 | JackRafterCut | bed (RS1) | corner end | square end, flush with outside of wall X |
| B2 | Mortise | bed | corner end | 66.7 square, **StartDepth 100** (B2's lap floor), depth 50 |

The faces and ends come out the same in **all 8 drawing directions** (post, B1 and B2 each drawn either way).

## Checks (15 new tests; 104 in all pass)

- **XSD 2.0.0:** the raw export and the canonical form are both valid.
- **Read-back:** face words, ends and StartDepths as in the table, in every drawing direction. One processing of each kind per member (C36).
- **Solids** (with shims): every volume within 5,000 mm³ of the hand calculation, and **zero interference** between every pair. The slack is the known 0.01 mm hidden extension (C52) and compas's ~0.1 mm drawn-lap clearance; the BTLx values are exact.
- **Sections:** `evidence/sections.png`: three plan cuts and two elevations through the corner.
- **Stable:** the canonical export is identical across runs and across a second `process_joinery()` (features neither lost nor duplicated).
- **Teeth:** swapping the top plate in the fixture fails 9 of the 13 Model B tests.

## Independent viewer (C73): Lignocam BTL Web Viewer 1.0.10363

- It read the file, listed the same processings per part (P1: Tenon. B1, B2: JackRafterCut, Lap, Mortise), and drew the corner: `evidence/lignocam_overview.png`, `evidence/lignocam_corner.png`.
- I compared its parse (the JSON it sends, printed by `lignocam_check.js`) with our export by eye, and every value matched. That comparison isn't automated.
- It marks Mortise `Inclination` as "defaulted": compas never writes it (C35), and the viewer applies the spec default of 90.
- **Data egress:** it parses in the browser, then sends each part's size and processing parameters (gzipped JSON, no names or positions) to `btlwebviewer.lignocam.com/api/geometry/v1/build`. My phase 0 guess ("client-side only") was wrong. Recorded in C73.
- Limit: its 3D view draws processings as transparent overlays, not cut timber, so it shows the processings sit in the right place, not the finished solids. The finished solids are checked by our sections and volumes.

## Found on the way

1. **Upstream bug: `Mortise` ignores `StartDepth` in the drawn solid** (BTLx is right). Spec p.56 confirms StartDepth runs from the reference face to the housing floor. Shimmed, with a canary. Added to C40.
2. **Trap:** `Tenon.from_plane_and_beam` centres the tenon itself; `start_depth` is an offset from centred. My first build added the centring twice, and the tenon came out against the outside face; the sections caught it. Added to C40.
3. The bug-report draft for upstream (C41) now covers three items: tenon trim, fillet edges, mortise StartDepth. Not posted.

## Adversarial review (fresh context)

It worked every number in `model_b.btlx` by hand from the spec, in world space, and found **no error in the file**. It
also found it correct in all 8 drawings and in 12 mirrored corners. It found these holes, now fixed:

| # | Finding | Fix |
|---|---|---|
| 1 | The joint assumed each plate is lapped at half its own height. With plates of different depth or height, the tenon would hit solid wood and the BTLx would still export cleanly | The lap height now comes from where compas actually puts it: half way across both plates' combined span (measured). It's checked against the real Lap depth, and the joint raises an error on any mismatch. It also refuses a "top" plate that sits lower than the other. Tested with deeper plates, a raised top plate and B1 on top, in all 8 drawings: the corner block is solid wood with no clash |
| 2 | `top_plate` wasn't validated: `"A"` gave mortises in air | Only `"a"` or `"b"`; fractions must be between 0 and 1 |
| 3 | A saved model couldn't be reloaded, and reloading loses the MM tolerance | The joint is importable by its save name. A round-trip test re-solves and gets an identical export. **Persistence must restore the tolerance** (C20) |
| 4 | 7 of 8 drawings checked only face and end | Every drawing now checks StartDepth, Depth, Length, Width and Height too, and the solid-wood/no-clash check runs in every drawing |
| 5 | Volume slack was loose | Residuals pinned to the measured values ±100 mm³ |
| 7 | The mortise canary searched source text | It now tests behaviour: does the upstream volume move with StartDepth? |
| 9 | A failure after the lap left features unrecorded; features without extensions crashed with a TypeError | Features recorded as they're added; a joint that couldn't be set up raises a proper joint error |

Open, recorded rather than fixed:
- **ElementNumber** (finding 8): compas writes the first 4 hex digits of the part GUID, which changes on every export and
  can collide (about 7% over 100 parts). The canonical form renumbers it, so it's for comparison only, never for the
  shop. Phase 9 assigns our own unique numbers (C33).
- **Processing order** (finding 10): B2's mortise StartDepth assumes the lap is cut first. Every Priority is 0, so
  nothing in the file enforces that order. Phase 9, with C37.
- **Lap end limits vary with drawing direction** (finding 6): the same lap comes out with different `FaceLimited*` flags,
  which should be equivalent. How the Hundegger treats them is unverified: one for the softwood test (C78).

## Golden file

`backend/tests/fixtures/model_b/model_b.btlx` (canonical form), checked by `backend/tests/test_golden.py`. The user looked
at the sections and the Lignocam view and confirmed the corner on 2026-12-08. `backend/tools/regen_golden.py` rewrites it
and prints the diff: human-run only, after the new geometry has been looked at (C0).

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
- Its own parse of every parameter matches ours exactly (captured in `lignocam_check.js` output).
- It marks Mortise `Inclination` as "defaulted": compas never writes it (C35), and the viewer applies the spec default of 90.
- **Data egress:** it parses in the browser, then sends each part's size and processing parameters (gzipped JSON, no names or positions) to `btlwebviewer.lignocam.com/api/geometry/v1/build`. My phase 0 guess ("client-side only") was wrong. Recorded in C73.
- Limit: its 3D view draws processings as transparent overlays, not cut timber, so it shows the processings sit in the right place, not the finished solids. The finished solids are checked by our sections and volumes.

## Found on the way

1. **Upstream bug: `Mortise` ignores `StartDepth` in the drawn solid** (BTLx is right). Spec p.56 confirms StartDepth runs from the reference face to the housing floor. Shimmed, with a canary. Added to C40.
2. **Trap:** `Tenon.from_plane_and_beam` centres the tenon itself; `start_depth` is an offset from centred. My first build added the centring twice, and the tenon came out against the outside face; the sections caught it. Added to C40.
3. The bug-report draft for upstream (C41) now covers three items: tenon trim, fillet edges, mortise StartDepth. Not posted.

## Proposed golden file

`docs/phase1/model_b.btlx` (canonical form). Once you've looked at the sections and the viewer and say it's right, it moves to
`backend/tests/fixtures/model_b/model_b.btlx` with a golden test and a regeneration tool. The commit will say you confirmed it.

# Phase 0.5: face-mapping matrix

Pinned: compas_timber 3.0.2, compas 2.16.0, compas_model 0.9.2 (`backend/pyproject.toml`).

**Question (brief v2):** can any face-by-convention design work, given that compas_timber picks
reference sides from the beam frame and its own topology, not from the carpenter's intent?

**Answer: yes, with one known exception that can be controlled.** Faces must be stored as carpenter
words and resolved to RS numbers at export. They must never be stored as RS numbers.

## How it was tested

| Piece | File |
|---|---|
| Spec: hand-written carpenter face words per member and per case, written before any run | `backend/src/oakframe/facemap/table.py` |
| Build one stock joint between drawn members (default section, as a drawing tool would) and write BTLx | `backend/src/oakframe/kernel/build.py` |
| Read-back from the XML alone (lxml, no compas): part frame, RS → world normal, StartX → which end | `backend/src/oakframe/export/readback.py` |
| Translate to words, judge against the spec | `backend/src/oakframe/facemap/matrix.py` (`python -m oakframe.facemap.matrix`) |
| Tests | `backend/tests/test_facemap.py` (73 tests) |

Cases: 56 single-joint builds.
- **Corner** (Model B members: P1, B1, B2): near corner and mirror-hand far corner × post drawn up/down
  × B1 drawn from/to the corner × B2 drawn from/to the corner = 16 drawings. Each drawing is built three
  times: the lap B1–B2 (`LLapJoint`), P1→B1 and P1→B2 (`LTenonMortiseJoint`).
- **Brace** (Model A members): right/left hand × post up/down × brace drawn foot→head / head→foot =
  8 drawings (`TTenonMortiseJoint`).

Each processing's face word and its end ("head", "corner end", …) are checked. A tenon's reference
face decides which way its long side runs (spec p.50), so the spec accepts the two faces that make
the tenon run along the member it enters. `INVARIANT` (same word in every drawing of a group) is
still available for faces carpentry really doesn't care about; no row uses it now.

## Results: 128/144 rows pass (the 16 failures are F1)

| Group | Processing | RS numbers seen | Words seen | Spec | Result |
|---|---|---|---|---|---|
| corner P1–B1 | P1 Tenon | RS1, RS3 | inside of wall Y, at head | in/outside of wall Y, head | PASS 16/16 |
| corner P1–B1 | B1 Mortise | RS1 | bed, at corner end | bed, corner end | PASS 16/16 |
| corner P1–B2 | P1 Tenon | RS2, RS4 | inside of wall X, at head | in/outside of wall X, head | PASS 16/16 |
| corner P1–B2 | B2 Mortise | RS1 | bed, at corner end | bed, corner end | PASS 16/16 |
| brace | brace Tenon | RS1 | lower edge, at head | upper or lower edge, head | PASS 8/8 |
| brace | post Mortise | RS1, RS3 | right / left (by hand) | right / left | PASS 8/8 |
| corner lap | B1 Lap / B2 Lap | RS1, RS3 | top **or** bed | B1 top, B2 bed | **FAIL 8/16** (F1) |
| corner lap | JackRafterCut ×2 | RS1 | bed, at corner end | INVARIANT, corner end | PASS 32/32 (F2) |

## Findings

**F0: RS numbers move, words don't (the dominant failure mode the brief feared is real).** The post's
tenon lands on RS1 in one drawing and RS3 in another, or RS2 and RS4, purely from drawing direction.
The carpenter word stays the same, because `MortiseTenonJoint` chooses faces by incidence to the other
member (`mortise_tenon.py:126-135`, `utilities.py:19-61`), not by RS number. **Consequence:** member
faces, the face checksum and the lockfile store words (or world directions). An RS number is an
export-time output only. Added as C43 (and C44 for F1).

**F1: the corner lap's top/bottom follows drawing direction (defect).** Both results are valid joints;
the defect is that the carpenter can't choose between them. `LapJoint._get_beam_ref_side_index`
(`lap_joint.py:92-103`) takes `beam_a.direction × beam_b.direction` when the centrelines intersect (the
offset vector is zero, so the flip never applies). Reversing either plate swaps which plate gets lapped
from the top. The post's direction has no effect. The pattern is exact: at the near corner B2 ends up on
top when both plates are drawn the same way relative to the corner, and at the far corner
when they are drawn opposite ways. Confirmed in solids, not just in the XML: in a 200×200 corner square
of B1, material is left only in the lower half when the read-back says "top", and the other way round
(probe of 12 builds).
- **Controllable:** `flip_lap_side=True` reverses it in every drawing (all 16 tested), and both
  choices of top plate can be reached in every drawing (`test_either_top_plate_reachable_in_every_drawing`).
- **Decided 2026-12-08 (user):** the plate on the longer wall sits on top by default, and the carpenter
  can override it at each lapped corner, stored with the joint. Drawing direction never decides.
  Open: the tie-break when both walls are the same length. Our code sets `flip_lap_side` from that choice and the read-back verifies it.
  Both compas results are sound laps; the defect is that compas chose by drawing direction rather than
  by the carpenter's choice. The spec's "B2 on top" is the Model B fixture's choice.
  Pictures: `evidence/lap_fail_and_fix.png`, `evidence/lap_all_drawings.png` (scripts `render_lap_*.py`).
- Canary test: `test_known_defect_lap_side_follows_drawing_direction` pins the exact pattern and fails
  if compas changes it.
- Feasibility test: `test_flip_lap_side_reaches_spec_in_every_drawing`.

**F2: `LLapJoint` adds an end cut to each plate (`l_lap.py:78-79`).** A `JackRafterCut` squares each
plate's end on the other plate's outside face, at the corner end in all 16 drawings, referenced on RS1
(bed) every time. It removes almost no wood: compas extends the stock exactly to that face. It wasn't in
the first spec. **Decided 2026-12-08 (user):** the end cuts are part of the joint, because stock arrives
with rough-sawn ends. Added to the spec. Picture: `evidence/end_cut.png` (script `render_end_cut.py`).

**F3: BTLx writes direction vectors to 3 decimals** (`0.707`), so the read-back has to normalise them.
A 45° brace's XVector has length 0.99985 as written: an unnormalised dot-product test at cos 1° fails.

## What the read-back's correctness rests on

- Its RS → normal table is asserted against compas's own `ref_sides` for every part and every RS in
  every case. That proves consistency with compas. Phase 0 checked compas against the spec, p.5.
- The words were confirmed against solids for the lap (F1) only. Tenon and mortise words were not
  checked against solids here, because the Tenon geometry bug (C40) makes those solids unreliable until
  the shim exists.
- Independent adversarial review: see below.

## Adversarial review (fresh context, 2026-12-08)

It found no wrong word in today's run, and confirmed independently of compas:
- Z = X × Y and the RS normals, from the spec p.5 drawings.
- StartX on RS1–4 runs from the RS5 end whatever the Orientation (spec p.10, p.32, p.50, and the
  exported values).
- Every direction→word sign in the table, for both hands.

It found five ways the check could pass on a wrong word. All are fixed:

| # | Hole | Fix |
|---|---|---|
| 1 | Tenon face marked `INVARIANT`, so a tenon turned across the plate would pass | Spec tightened: the faces that make the long side run along the entered member (mutation check: 16 tests fail) |
| 2 | `INVARIANT` accepted an unmapped `?` face | Any `?` word fails |
| 3 | On RS5/RS6, StartX runs along the end face, so "which end" was a guess | Reported as UNSUPPORTED, which fails |
| 4 | A missing StartX silently read as the far end | The read-back raises |
| 5 | Member match took the first hit on an infinite line | Must match exactly one member; collinear members raise (marked `shortcut:`) |

Open, not fixed (none affects the current cases):
- Tenon `Rotation` is not read back. With Rotation ≠ 90 the long side turns, so the face rule in #1
  assumes Rotation = 90. Read it back once the joint designer can set it.
- Lap `Depth` / Mortise `StartDepth` sign is ignored. What a negative value means is unverified.
- The read-back's 1e-6 check against compas normals will raise (loudly, never falsely) for members at
  angles where 3-decimal vectors are off by more than 1e-6, e.g. 30°. Loosen to about 1e-3 when such a
  case is added.

## Not covered (deliberately)

- Argument order to the joint (`LLapJoint(B1, B2)` vs `(B2, B1)`) also enters the cross product. Our
  kernel controls the order, so it isn't a drawing variable, but the kernel must still set the flip
  from intent, never from argument order.
- Sections rotated about their own axis (a non-default `z_vector`). A drawing tool gives the default.
  If the UI ever lets the carpenter roll a member, add it as a matrix axis.
- `CompositeJoint` / the through-lap node: phase 6 (`NodeJoint`). Each pairwise joint here is the face
  question only.

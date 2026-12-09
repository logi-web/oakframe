# Glossary

This project uses three vocabularies that collide: **carpentry**, **BTLx** (design2machine
spec, 2.0–2.3) and **compas_timber 3.0.2** (the installed source). Each row maps them onto
the **code name** we use. Code names come from this file. If a name isn't here, add it here
before using it.

Status: **V** = verified against the installed source or the spec PDF (citation given).
**U** = unverified; do not rely on it until verified.

## Datums and coordinates

| Carpentry | BTLx | compas_timber 3.0.2 | Code name | Status / notes |
|---|---|---|---|---|
| Reference face (the face the square rule lays out from, chosen at stock intake) | Reference side **RS1–RS6** (1-based) | `ref_sides[0..5]` (**0-based**), `ref_side_index` | `reference_side` stored as `RS1`..`RS6` (1-based) everywhere; convert only at the compas boundary in `kernel/` | V: spec p.5; `base.py:261`. The writer adds +1 (contribution guide). |
| Two reference faces (adjacent, square to each other) | RS1 + the RS adjacent to it (RS2 or RS4) | not modelled. RS order is derived from the beam frame | `member.reference_faces` → encoded as the beam frame orientation (4 rotations about the axis × 2 start ends) | V that compas derives RS from frame + blank (`base.py:246-277`). The encoding rule is a **proposal pending review**. |
| Arris (an edge of the timber) | Reference edge **RE1–RE4** (the zero edge of RS1–RS4) | `ref_edges` | `reference_edge` | V: spec p.5; `base.py:280`. |
| — | Part coordinate system: X along length, **Y along height**, **Z along width**, origin at the ReferencePoint | `ref_frame` (origin `blank.points[1]`) | `part_frame` | V: spec p.5; checked numerically on a 100×150 beam (all six RS frames lie on blank faces). |
| Start end / end end | RS5 / RS6; `Orientation="start"/"end"` | `beam.frame.point` = centreline start | `start_end`, `far_end` | V |
| Bent / cross-frame; wall frame | — (BTLx has no assembly datum) | — | `Frame2D` with `plane` + `origin` | Our concept. Gets the framing-floor elevation view. |
| Working plane | — | — | `working_plane` (cursor only, free to rotate) | Our concept. Never recorded in the save file's geometry. |
| Defining datum | — | — | `defining_datum` | Our concept. Changes only through an explicit act. |
| Storey | `Storey` part attribute (string) | — | `storey` | V: written as `""` by `BTLxPart.base_attr`. |

## Stock and members

| Carpentry | BTLx | compas_timber 3.0.2 | Code name | Status / notes |
|---|---|---|---|---|
| Member / stick / timber | `Part` | `Beam` (rectangular prism only) | `Member` (ours) → `Beam` in kernel | V |
| Blank (stock as delivered, before cutting) | `RawPart` (stock); `Part Length` = cut length | **`blank`** = a box *including joint extensions*; `shape` = nominal box | `stock` for the carpenter's blank; `cut_blank` for compas's `blank` | **Collision.** compas "blank" ≠ carpenter "blank". V: `beam.py:120`. |
| Cut length | `Part/@Length` | `blank_length` (length + max start/end extensions) | `cut_length` | V: `btlx.py:585`, `beam.py:132`. |
| Section width × depth | `Part/@Width`, `Part/@Height` | `width` (local y), `height` (local z) | `section_width`, `section_depth` | V. BTLx height runs along part Y, width along part Z. |
| Grain | `GrainDirection` | — (assumed along X) | `grain` | V: writer emits it. |
| Jowl (post head flared wider than the shank) | none. Must be stock at jowl size with the shank cut down (e.g. `Lap`/`LongitudinalCut`) | not representable: `Beam` is a constant-section prism | `jowl` | **Constraint**: a jowled post is jowl-sized stock plus processings. U: which processing the Hundegger prefers. |
| Reserve (wood no joint may take; e.g. relish) | — | — | `reserve` | Our concept. Checked by the rule resolver. |
| Relish (wood beyond a mortise toward the member's end) | — | — | `relish` (a kind of `reserve`) | Our concept. |
| Role: post, plate, tie, brace, girt, sill, rafter | — | `main_beam` / `cross_beam` are per-joint roles only | `role` (`POST`, `PLATE`, `TIE`, `BRACE`, …) | Precedence for node-box orientation: post > plate > tie > brace. |
| Node (N1, N2, …): a point where centrelines meet or end | — | — | `Node` (free point, or `on` a timber at a `distance` from an `origin` end node) | Our concept (C83). |
| Edge: a timber's centreline between two nodes; type post / beam / brace | `Part` once resolved | `Beam.from_centerline` | `Edge` (document) → `Member` (resolved) → `Beam` | Names P#, B#, Br# follow the type. |
| Brace set-out: drop, run, angle from the corner | — | — | `Document.brace` / `set_brace`, `lock` | Our concept (C84). |
| Rafter: a sloping timber that is not a corner-triangle brace | `Part` | `Beam` | `Edge` type `rafter`, `Document.pitch` / `set_pitch` | Our concept (C87). Pitch from level, run in plan, rise up. |

## Joints and processings

| Carpentry | BTLx | compas_timber 3.0.2 | Code name | Status / notes |
|---|---|---|---|---|
| Joint / node | — (BTLx stores processings per part, no joints) | `Joint` subclasses; `CompositeJoint` for 3+ | `Node` (ours, the node box) | V |
| Detected intersection | — | `JointCandidate` → `Cluster` (union-find over KDTree pairs, `get_clusters_from_joint_candidates`) | `Intersection` | V: `cluster.py`. `NBeamKDTreeAnalyzer`/`TripletAnalyzer`/`QuadAnalyzer` were **removed in 2.1.0-dev0** (CHANGELOG). |
| Topology T / L / X / I / Y / K | — | `JointTopology.TOPO_*` | `topology` | V. **Model B detects as three TOPO_L pairs → one TOPO_Y cluster**, and only with `max_distance ≥` half the plate depth. |
| Contested volume at a node | — | — | `NodeBox` | Our concept. |
| Sub-volume, owned by one member | — | — | `SubVolume.owner` | Our concept. |
| Cutting operation | **Processing** | `BTLxProcessing` subclass ("feature") | `processing` | V. compas also says "feature" for the same thing. |
| Tenon **length** (how far it projects from the shoulder) | Tenon **`Height`** | `Tenon.height`; `MortiseTenonJoint.height` | `tenon_projection` | **Collision.** V: spec p.50 diagram; compas sets `mortise.depth = tenon.height` (`mortise_tenon.py`). |
| Tenon **width** (wide dimension, along the shoulder) | Tenon **`Length`** | `Tenon.length` | `tenon_breadth` | **Collision.** V: spec p.50. |
| Tenon **thickness** | Tenon **`Width`** | `Tenon.width` | `tenon_thickness` | **Collision.** V: spec p.50. |
| Shoulder | the Tenon's cutting plane (StartX/StartY/Angle/Inclination) | `Tenon.from_plane_and_beam(plane=…)` | `shoulder_plane` | V |
| Mortice / mortise | `Mortise` (Depth, Length, Width; **no `Inclination`** written) | `Mortise` | `mortise` | V: `mortise.py:65` omits Inclination ("gives an error in BTL Viewer"). |
| Housing (shallow full-section recess) | `Pocket` / House processings | not implemented ("TODO … once housing is implemented", `mortise_tenon.py`) | `housing` | V that it's absent in compas. U: which BTLx processing to use. |
| Lap / halving | `Lap` | `Lap`, `LLapJoint`/`TLapJoint`/`XLapJoint` | `lap` | V |
| Square end cut / angled end cut | `JackRafterCut` | `JackRafterCut` | `end_cut` | V |
| Two-plane end cut | `DoubleCut` | `DoubleCut` | `double_end_cut` | V |
| Peg hole / bore | `Drilling` (one per part) | `Drilling.from_line_and_element(line, element, diameter)` | `bore` | V |
| Peg (trenail) | — | — | `Peg` (resolved in a late pass, makes one `bore` per member it passes through) | Our concept. |
| Draw-bore (peg hole in the tenon offset toward the shoulder) | two different `Drilling`s | one shared line → no offset possible | `drawbore_offset` | V that compas has no offset. We must make a separate bore line per member. |
| Scarf (splice) | `SimpleScarf` (has its own drill holes) | `SimpleScarf`, `ISimpleScarf` (TOPO_I) | `scarf` | V |
| Teazle tenon (tenon on a jowled post head into the tie) | Tenon | — | `teazle_tenon` | U: modelling approach. |
| Square rule / scribe rule | — | — | `layout_rule` | We implement the square rule only. |

## Test configuration and checks

| Term | Meaning |
|---|---|
| Elevation (viewport) | The true-shape view of one wall or bent: orthographic, square to its frame plane, seen from outside the building. In Model B: "wall X", "wall Y". |
| Section (of a timber) | Written depth × thickness: depth in the wall plane, thickness across it. A 150 × 100 brace is 150 deep in the wall and 100 thick. Code: `height` × `width` (C81). |
| Frame document | The saved frame: walls/bents, timbers, joints (`persistence/document.py`). Source of truth; the compas model is rebuilt from it (C82). |
| `B1`, `B2` | The two wall plates of the corner joint, lapped to each other (`plate_x`, `plate_y` in the phase 0 spike). In the Model B fixture B2 sits on top. |
| Top plate (of a lapped corner) | The plate that sits on top, lapped from below. **Default: the plate on the longer wall sits on top** (wall length, not the length of one plate piece). **The carpenter can override it per corner**, stored with the joint. Never inferred from drawing direction (decided 2026-12-08). Equal-length walls: the front wall's plate goes on top (needs the building datum to mark which wall is the front). Code: `top_plate`, which the kernel turns into `LLapJoint(flip_lap_side=…)`. |
| `P1` | The corner post, tenoned up into the plates. |
| Corner post tenon through lap | Library joint: P1's tenon passes up through B1's half of the lap and into B2's half. **The normal form**, and Model B's fixture. Tenon typically small and square in section. |
| Corner post tenon into lower plate | Library joint: P1's tenon enters B1 only and stops at the lap line. A different joint, chosen by the carpenter. |
| Hand / handedness | A corner is chiral. The far end of the same wall is the mirror hand. |
| Face checksum | The face the carpenter declared by placement, compared with the emitted ReferencePlaneID. |
| Read-back | Parse the exported BTLx and turn each processing into carpenter words. |
| Nominal / measured | Whether a stock dimension is the drawn size or the size taped on the actual stick. |

## Rules and resolution (our concepts)

| Term | Meaning |
|---|---|
| `Intent` | What a dimension is trying to be, written as a **fraction of a timber's width** so that it scales with the stock (e.g. tenon thickness = ⅓ of the timber width). A fixed number is never an intent; a fixed limit can only appear as a guard or a rung. |
| `Guard` | A condition that must hold (e.g. relish ≥ 4× tenon thickness). |
| `Rung` | An authored fallback with a stored **reason text**. Reasons are never executed. |
| `Freedom` | A declared range a dimension may move within. |
| `Resolution` | One of `SATISFIED` / `BY_NAMED_DEVIATION` / `REFUSED`. |
| `Lockfile` | A committed record of which rung fired against which stock, per joint. |

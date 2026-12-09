# Constraints

Constraints are rules the code must obey. Each one names the evidence it comes from. A change
to this file needs a human reason in the commit message.

## C0. THE GOLDEN FILE RULE (absolute)

**Never update a golden BTLx file to make a failing test pass.** When output changes and a
golden test fails, that is the signal, not the obstacle. A golden file changes only when a
human has looked at the new geometry and confirmed the change is correct, and the commit
message says why.

Everything else in the verification stack depends on this holding. No tool, script or agent
may regenerate golden files as a side effect. Regeneration is a separate, explicit command,
and its output is reviewed as geometry (render plus section), not as a text diff.

## Process

- **C1. Phase gates.** Stop at the end of each phase, show the output, and wait. Don't start the next phase.
- **C2. Look before claiming.** Render, screenshot and inspect geometry before saying it works. "Tests pass" is not evidence: the tests came from the same process as the joint. Phase 0 proved this. The stock pipeline produced XSD-valid BTLx, zero interference and no errors for a Model B whose post had **no tenon at all** (`docs/phase0/evidence/sec_stock.png`).
- **C3. Ground every compas_timber and BTLx claim** in the installed source (pinned version) or the spec PDF in `vendor/btlx/`, and cite it. Mark anything else unverified.
- **C4. Doubt-driven review on geometry decisions.** Frames, reference sides, ownership, processing parameters.
- **C5. Names come from GLOSSARY.md.**

## Environment

- **C10.** Python 3.11; `compas_timber>=3.0,<4` (3.0.2 at the time of writing). Millimetres throughout. No unit system.
- **C11.** Headless Linux. No Rhino or Windows-only dependency anywhere in the build or test path.
- **C12.** `compas_brep[occ]` is required. Without the `[occ]` extra, compas_brep imports fine but has no kernel. Verified: OCP 8.0.1 works headless (`docs/phase0/spike/brep_check.py`).
- **C13.** Use `compas_brep.Brep`, never `compas.geometry.Brep`. The latter has no plugin in this stack and raises `PluginNotInstalledError`. Note that `compas_timber/fabrication/birds_mouth.py` uses the wrong one.
- **C14.** compas_brep booleans return a **list** of Breps (`brep.py:162`).

## Units and tolerance

- **C20.** Every `TimberModel` is built with `tolerance=Tolerance(unit="MM", ...)`. The compas default `TOL.unit` is `"M"`, and `BTLxWriter` multiplies every value by 1000 when the unit is `"M"` (`btlx.py:_create_part`, `_create_processing`). A mm model on the default tolerance exports 1000× too large. A test must assert the unit on every model the kernel builds. The compas JSON save format does not keep the model tolerance: persistence must restore MM on load.

## Export (BTLx)

- **C30.** `BTLxWriter.errors` must be empty, or the export fails. The writer otherwise **drops a processing it can't serialise and still writes the file** (`btlx.py:_create_part`).
- **C31.** The exported file must not depend on whether geometry was computed. The writer adds `<Shape>` only `if element._geometry`. In Model A it **crashed** in `shape_strings` after geometry had been computed, and succeeded before. Decide either to always strip `<Shape>` or to always compute it in a fresh process. Never leave it to viewing order.
- **C32.** Every export is validated against the XSD offline (`vendor/btlx/local_btlx_*.xsd`). XSD validity is **necessary, not sufficient**: the wrong Model B was valid.
- **C33.** Golden comparison canonicalises volatile fields before diffing: `FileHistory/InitialExportProgram/@Date,@Time,@ProgramVersion,@ComputerName,@UserName`, `Part/@GUID`/`PartRef` GUIDs, `Part/@ElementNumber` (= `guid[:4]`), and `-0.000` → `0.000`. Nothing else is canonicalised. The canonical form is for comparison only, never for the shop: it renumbers ElementNumber and GUIDs. compas writes ElementNumber as the first 4 hex digits of the part GUID, which changes on every export and can collide; phase 9 assigns our own unique numbers.
- **C34.** `ComputerName` and `UserName` are read from the environment into the shop file. Set them explicitly. Never leak them.
- **C35.** We emit **BTLx 2.0.0** (decided 2026-12-08). compas_timber writes `Version="2.0.0"`. For the processings we use, 2.0 → 2.4 differ only in: `ProcessID` required, Mortise child order (`Inclination` moved after `Slope`), and the Drilling `DepthLimited` default (`no` → `yes`) (`docs/phase0/BTLX_COMPATIBILITY.md`). Therefore: always write `DepthLimited`; never write Mortise `Inclination` unless it is ordered for the declared version; CI validates against both 2.0.0 and 2.4.0.
- **C37.** `ProcessID` semantics are undefined in the XSD and manual, and compas writes `0` for every processing. Write unique non-zero IDs per part until a consumer confirms otherwise (unverified).
- **C36.** A member gets **at most one** processing per contested sub-volume. Two `Tenon`s on one post end is an error (this is what CompositeJoint produced for Model B).

## Geometry trust

- **C40.** Known compas_timber 3.0.2 defects that make **rendered solids lie** while the BTLx parameters may be fine:
  - `Tenon.apply` / `DovetailTenon.apply` trim the tenon volume, which is in local space, against `beam.ref_sides`, which are in model space (`tenon.py:580`, `dovetail_tenon.py:671`). **Any beam not at the world origin silently loses its tenon.** Proved by translation and rotation tests and fixed by a local-space patch (`docs/phase0/spike/frame_test*.py`).
  - `Tenon`/`Mortise`/`Dovetail*` `.fillet(radius, edges)` passes `BrepEdge` objects where compas_brep 0.4.2 expects edge **indices**, so every non-SQUARE shape fails. Before failing, `Tenon.apply` has already trimmed the solid **in place**, so the failed feature is **half-applied**.
  - `Mortise.volume_from_params_and_beam` ignores `StartDepth` (`mortise.py:498-524`), so a mortise starting below its face (spec p.56: at a housing or lap floor) is drawn at the face. The BTLx `StartDepth` is written correctly. Found in phase 1 (B2's mortise below its lap). Shim: `kernel/shims/mortise_start_depth.py`.
  - Not a defect but a trap: `Tenon.from_plane_and_beam` centres the tenon itself, so its `start_y`/`start_depth` are **offsets from centred**, not distances from the face (`tenon.py:398-399, 467-476`).
  - The drawn lap is ~0.1 mm oversize from compas's internal clearances (`lap.py` `_planes_from_params_and_beam`); the BTLx lap is exact.
  - Any feature failure goes into `element.debug_info`, not an exception. **`debug_info` must be empty or the node shows red.**
- **C41.** Every shim for an upstream defect lives in `kernel/shims/`, has a **canary test** asserting the defect still exists upstream (so the shim gets removed when it's fixed), and is reported upstream.
- **C42.** Verify joints by measurement, not appearance: per-member volume deltas against the expected processing volumes, pairwise interference volume = 0, and plan/elevation sections. A joint is not "done" without a section image.
- **C43.** Faces are stored as **carpenter words** (or world directions), never as RS numbers. An RS number is an export-time output, checked by read-back. Phase 0.5 F0: drawing direction moves the post's tenon between RS1 and RS3 while the word stays the same.
- **C44.** Never rely on a stock joint's default side choice where carpentry has a preference. Set it from intent (e.g. `flip_lap_side` from the carpenter's chosen top plate), then verify by read-back. Top plate at a lapped corner, in order: (1) the carpenter's override stored with the joint, (2) default: the plate on the longer wall, or on the front wall when both are the same length, (3) never drawing direction (decided 2026-12-08). Phase 0.5 F1: `LLapJoint` picks top/bottom from drawing direction.
- **C79.** The viewport draws the kernel's cut solid (shims installed), never a nominal box or a separate display model. A test asserts each display mesh encloses the solid's volume. A member with anything in `debug_info` is drawn red and named (C40). Elevations are orthographic, square to the frame plane, and cannot rotate.
- **C80.** The reference-side overlay is read from the exported BTLx (read-back plus the spec's part frame), never from compas `ref_sides`. A test asserts which face carries each Model B processing.
- **C81.** A section is "depth in the wall × thickness". For a non-vertical timber, compas `height` is the depth (it lies in the vertical plane through the centreline) and `width` is the thickness. A vertical timber's height runs along world X by compas default, so a non-square post's facing is not yet chosen by intent: decide it with roles (phase 5) by passing `z_vector`, which changes the BTLx. That needs the golden-file process (C0).
- **C82.** The frame document (`persistence/document.py`) is the source of truth, saved atomically after every edit. The compas model is always rebuilt from it, never saved. Joint failures turn members red and never stop the scene being served.
- **C83.** The frame is a wireframe: named nodes (N#) joined by centreline edges, each with a type (post, beam, brace), a material (oak) and a section typed as depth × thickness. A timber's ends are its nodes, so timbers sharing a node move together. A node on a timber is held as a c–c distance from one of that timber's end nodes and slides along it. Schema 2; schema 1 files are migrated on open. Typing a timber's length slides the end fewer timbers meet at (a post's foot, a beam's open end; on a tie the second end) along the timber; an end sitting on another timber never moves, and a set-out brace's length is not typed.
- **C84.** A brace is a sloping timber that closes a triangle of exactly three nodes: the corner where two timbers meet, and its two ends, one on each of those timbers. A sloping timber that doesn't close one is a rafter (C87), and a timber with a brace on it can't be deleted until the brace is. A timber's type follows from its shape (plumb post, level beam, triangle brace), so the carpenter never picks it. A brace is set out from its corner: drop (down the steeper timber), run (along the other) and angle (between brace and beam, at the run node). Exactly one of the three is locked (drop by default); typing another value moves the third by the law of sines. A brace that cannot close (angle ≥ 180° − corner angle, or a node off its timber) is refused and nothing changes.
- **C85.** Posts are locked plumb and beams level (to 0.01 mm end to end); only a brace may lean. Moving a node carries the frame with it: the far ends of its posts follow it across, the far ends of its beams follow it up and down, and so on. An edit that would still tilt a post or beam (an end sitting on another timber, or a sloping timber typed post/beam) is refused. A drawn timber's type comes from the same test. A post or beam that is already off (from an old file) may stay off. If it is within `max_lean` of plumb or level (20° up to 300 mm long, falling evenly to 5° at 2 m, then 5°), it shows red with Straighten vertical / horizontal buttons; the end fewer timbers meet at moves. Further out, the slope is taken as deliberate: no button, not red.
- **C87.** A sloping timber that doesn't close a corner triangle is a rafter (R#, 150 × 75 by default). It is set out by pitch (degrees from level), run (in plan) and rise, with one padlock (run by default); typing another value moves the end fewer timbers meet at (an end on another timber stays). A rafter is never plumb or level, and its slope is never "straightened". Old sloping timbers beyond `max_lean` open as rafters.
- **C86.** The panel's "cut" length is compas `blank_length`, which the writer emits as BTLx `Part/@Length` (end of joint to end of joint); c–c length is node to node.

## Determinism

- **C50.** Same input → byte-identical canonical BTLx. Watch out for `CompositeJoint.elements = tuple(set(...))` (order not guaranteed) and `Cluster.elements` (a set). Never iterate a set to produce output order.
- **C51.** compas_timber `_set_unset_attributes` uses `value or default`, which silently replaces an authored `0`. Our rule resolver passes every dimension explicitly. No compas default may reach the BTLx unrecorded.
- **C52.** Hidden constants such as `extension_tolerance = 0.01` (`t_tenon_mortise.py`, `l_tenon_mortise.py`) show up in every StartX. Record them in the lockfile as library rungs, so that no number exists without a named source.

## Standing checks (every phase from 0.5 on), from brief v2

- **C70. Box-orientation invariance.** Resolve the same node with the box aligned two different ways. The canonical exported processings must be identical. If they differ, the box is leaking into the output.
- **C71. Face as checksum.** The face a carpenter declares by placement is compared with the ReferencePlaneID compas_timber actually emitted. Disagreement is a red node. Never correct it silently.
- **C72. Read the BTLx back.** Every export is parsed and each processing is translated into carpenter words. Tests assert on those words, not only on numbers.
- **C73. Independent verification.** The phase 1 gate is a viewer we didn't write. It must never quietly become "our own tests pass". The Lignocam BTL Web Viewer parses in the browser but **sends every part's size and processing parameters (gzipped JSON) to Lignocam's geometry server** (checked 2026-12-08, `docs/phase1/lignocam_check.js`). Fine for test fixtures; never for a client's job without their consent.
- **C74. Nominal vs measured.** Every stock dimension is marked nominal or measured, and the lockfile shows which one each resolution used.
- **C75. Pinned library versions.** A frame pins the library joint versions it uses. Editing a library joint never re-cuts a pinned frame; it shows a diff.
- **C76. Mirror is a datum change.** Mirroring or reversing the drawing direction is tested as a datum change (phase 0.5 matrix), never assumed harmless.
- **C77. No processings outside a joint.** Every processing is added by a `Joint` subclass that records it in `self.features`. Otherwise `process_joinery()` won't clear it and it survives re-solves.
- **C78. Softwood first.** Softwood test stubs before any oak, once per machine.

## Authoring

- **C60.** The carpenter never sees a file, a parameter form or a command line. The data model is a save format.
- **C61.** No freeform geometry. Every solid is drawn from members and processings.
- **C62.** The node box is a drawing, not a datum. Every sub-volume resolves into its owner's reference-side frame.

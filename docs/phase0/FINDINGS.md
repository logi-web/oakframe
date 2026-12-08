# Phase 0: what compas_timber 3.0.2 actually is, and a proposed layout

All claims cite the installed source (`.venv/.../compas_timber`, version 3.0.2), the
repository docs at commit `21db42e` (main, *ahead* of 3.0.2), or the BTLx 2.3 PDF in
`vendor/btlx/`. Spike scripts in `spike/` reproduce every number below.

## 1. Environment check

- `compas_brep 0.4.2` + `cadquery-ocp-novtk 8.0.1` run headless on Linux, Python 3.11.
  Boolean difference of a 200 mm cube and a Ø60 cylinder: volume 7,434,513.322 mm³ against
  analytic 7,434,513.322 (error 2e-9). `spike/brep_check.py`.
- You need the `compas_brep[occ]` extra. `compas.geometry.Brep` has no plugin, and
  compas_timber uses `compas_brep.Brep`.

## 2. Object model as found

```
TimberModel (compas_model.Model)
├── elements: Beam | Plate | Panel | Fastener…     (TimberElement base)
│     Beam = frame + length + width + height; constant rectangular section only
│       shape  = nominal box
│       blank  = box incl. joint extensions (max over joints, keyed by joint guid)
│       ref_frame / ref_sides[0..5] / ref_edges  ← DERIVED from frame + blank
│       features: list[BTLxProcessing]            ← the only fabrication truth
│       compute_elementgeometry(): Brep(blank) then feature.apply() in order;
│                                  failures → element.debug_info (not raised)
├── joint_candidates: JointCandidate (Data; pairwise; topology+location only)
│       produced by compute_topologies()/connect_adjacent_beams(max_distance)
│       grouped by get_clusters_from_joint_candidates() → Cluster (union-find, KDTree)
├── joints: Joint (Data)
│       SUPPORTED_TOPOLOGY, MIN/MAX_ELEMENT_COUNT (2/2 default)
│       add_extensions() → beam.add_blank_extension(s, e, self.guid)
│       add_features()   → BTLxProcessing alt-constructors → element.add_features()
│       stores element GUIDs; restore_elements_from_keys() on load
│       MortiseTenonJoint(abc) → TTenonMortiseJoint (T), LTenonMortiseJoint (L), TOliGinaJoint
│       ISimpleScarf (I) → SimpleScarf processing (has its own drill holes)
│       CompositeJoint(joints=[pairwise…]) MIN 3, MAX None, TOPO_UNKNOWN
└── process_joinery(): clear all → extensions for all → features for all
                       returns BeamJoiningError list (does not raise by default)

BTLxProcessing (Data, ABC): PROCESSING_NAME, ATTRIBUTE_MAP{XmlName: AttributeSpec}
    alt constructors: Tenon.from_plane_and_beam, Mortise.from_frame_and_beam,
    Lap.from_volume_and_beam, Pocket.from_volume_and_element,
    Drilling.from_line_and_element, JackRafterCut.from_plane_and_beam,
    DoubleCut.from_planes_and_beam, SimpleScarf.from_beam_and_side
    inverse: *_from_params_and_beam(); apply(geometry, element)
    *Proxy variants (Lap, Pocket, JackRafterCut, DoubleCut, Drilling): defer construction

BTLxWriter: Version="2.0.0"; Part per element; Processings in element.features order;
    optional <Shape> only if geometry already computed; failures → writer.errors (file
    still written)
```

Removed or renamed relative to the brief: **`NBeamKDTreeAnalyzer`, `TripletAnalyzer`,
`QuadAnalyzer` no longer exist.** They were removed in 2.1.0-dev0 (CHANGELOG) and replaced by
`JointCandidate` → `get_clusters_from_joint_candidates` → `Cluster`. `CompositeJoint` was
added in 3.0.0. It doesn't appear in the published class diagram.

## 3. Does CompositeJoint handle Model B?  **No.**

Model B: post 200×200 (top at z = 2400), two 200×200 plates lapped over it at the corner.
Composite = `LLapJoint(px, py)` + `LTenonMortiseJoint(post, px)` + `LTenonMortiseJoint(post, py)`,
square tenons, `height = 200`.

CompositeJoint only **delegates**: each sub-joint computes and applies its own features, with
no shared state (`composite_joint.py`, 109 lines). Measured results:

| | stock 3.0.2 | with the local-space tenon patch |
|---|---|---|
| post processings | `Tenon@RS3`, `Tenon@RS4` (two tenons on one end) | same |
| post tenon left | **none** (volume = 200×200×2400.01 exactly) | **one**, plate_y's (+4,000,000 mm³) |
| plate mortises | two, **90° apart** | two, 90° apart |
| post ↔ plate_x interference | 0 (nothing left to interfere) | **999,500 mm³** |
| joinery errors / debug_info / writer errors / XSD | none / fillet error if non-square / none / **valid** | none / none / none / **valid** |

Plan sections: `evidence/sec_stock.png`, `evidence/sec_patched.png`. At z = 2450 the post
tenon runs along y while plate_x's mortise runs along x. The overlap is 2 × 100 × 50 mm² ×
100 mm = 1.0e6 mm³, matching the boolean.

Why:
1. **Each pair picks its own tenon orientation** from its own ref-side incidence, so the two
   tenons disagree by 90°.
2. **The second `Tenon` trims away the first**, because each Tenon cuts everything beyond its
   shoulder and then adds back only its own tenon. The result depends on the order of the
   sub-joints.
3. **Nothing models "one tenon passing through two members"**: each plate's mortise comes
   from a different tenon.
4. **Nothing detects the conflict.** Every check that exists passes.

Passing `rotation=90` to one sub-joint had no measurable effect. I haven't found out why
(unverified).

**Conclusion:** the node box must be our own `Joint` subclass, a `NodeJoint` with
`MAX_ELEMENT_COUNT = None`. It computes ownership first and then emits **exactly one
processing per member per sub-volume** through the stock alt-constructors. We keep
`TimberModel`, `process_joinery`, the processings and the writer. We don't use CompositeJoint.

## 4. Model A (brace into post), stock pipeline

`TTenonMortiseJoint(brace, post)` + a Ø20 `Drilling` on both members from one shared line.
BTLx is valid. Processings: brace `Tenon@RS1` + `Drilling@RS2`; post `Mortise@RS3` +
`Drilling@RS2`. **Stock 3.0.2 drops the brace tenon from the solid** (Δ volume against the
patched run = 358,183 ≈ 50×150×50 tenon − Ø20×50 bore). Patched elevation:
`evidence/a_patched.png`. There's an unexplained sliver at the lower end of the mortise:
**open for the doubt review**. The default tenon (50 thick, **50 projection**) is
compas_timber's `or`-default, not a sane oak joint. Rules will replace it.

## 5. BTLx facts (spec 2.3, p.5 and p.50)

- Part frame: X along length, **Y along height, Z along width**. RS1 = Y=0 face, RS2 = Z=0,
  RS3 = Y=height, RS4 = Z=width, RS5 = start end, RS6 = far end. Each zero point is on RE1–RE4.
  compas `ref_sides` agrees: checked numerically on a 100×150 beam.
- Tenon: `Height` = projection, `Length` = long side, `Width` = thickness (see GLOSSARY).
- compas emits 2.0.0. The spike files validate against 2.0.0 as-is, and against 2.1/2.2/2.3
  with only `Version` changed (structural only).
- BTL viewer: not investigated yet (the index page is reachable now). Its platform is
  unverified.

## 6. Module layout: AGREED 2026-12-08 (phase 0 closed)

```
backend/
  pyproject.toml                 # py3.11, compas_timber>=3.0,<4, compas_brep[occ], fastapi
  src/oakframe/                  # name is a placeholder
    datum/        building, storey, frame2d (bent/wall plane+origin), working_plane vs
                  defining_datum, member reference faces → beam-frame encoding (8 cases)
    members/      Member (stock, role, reference_faces, reserves) — no compas imports
    nodes/        NodeBox (orientation from frame2d + role precedence, triad),
                  SubVolume(owner), palette shapes → ProcessingIntent, peg/through late pass,
                  ownership invariants (partition, one owner, reserves untouched)
    rules/        Intent, Guard, Rung(reason: str), Freedom; resolver → Resolution;
                  lockfile read/write/diff — pure Python, no compas, heaviest tests
    library/      joint definitions as data; filter by topology + roles; duplicate-and-modify
    kernel/       THE ONLY package that imports compas_timber/compas_brep:
                  build TimberModel(MM), NodeJoint(Joint), ProcessingIntent → BTLxProcessing,
                  solids + sections + measurements; shims/ (+ canary tests per C41)
    export/       BTLx: writer wrapper, hard gates (C30, C31), canonicaliser (C33),
                  offline XSD validation against vendor/btlx;
                  readback.py: parse each processing's ReferencePlaneID → carpenter words
                  ("mortice on P1, outside of bent"); face checksum vs declared face
    facemap/      phase 0.5 matrix: hand-written table of carpenter face words per case
                  (post up/down, each plate either direction, mirror-hand corner, brace
                  handedness) → asserts against readback. The table is the spec.
    persistence/  compas JSON save format + schema version + migrations
    api/          FastAPI routes (thin); OpenAPI → TS client
  tests/
    fixtures/model_a/, model_b/   source.json, golden.btlx, golden.lock, golden sections (png)
    test_golden.py                C0: compares canonicalised output; never writes
    test_rules/ test_export/ test_kernel_canaries/ test_ownership/
  tools/regen_golden.py           explicit, human-run, prints renders for review
frontend/  (Vite + TS + three.js)
  src/api/          generated client
  src/scene/        perspective view, framing-floor elevation per Frame2D (1:1, primary),
                    node-box view, triad, section planes
  src/modes/frame/  draw timbers, roles, intersections, tenon-direction confirm, joint pick
  src/modes/joint/  test-pair sticks, stock/angle sliders, explode = assembly check,
                    duplicate-and-modify first
  src/resolution/   red REFUSED nodes, lockfile diff as before/after 3D
vendor/btlx/        XSDs + PDFs + SHA256SUMS + PROVENANCE (licence TBD)
GLOSSARY.md  CONSTRAINTS.md
```

Library versioning: a frame pins each library joint version it uses. Editing a library
joint never re-resolves pinned frames; they show a diff (the lockfile carries the pin).

Dependency direction: `members, datum, rules, library, nodes` → (data only) → `kernel` →
`export`. The rule resolver and the ownership logic can be tested without OCC.

## 7. Reconciliation with brief v2

| v2 says | What phase 0 found | Consequence |
|---|---|---|
| "Prefer `CompositeJoint` for multi-member nodes"; "hand-attaching processings puts you outside that tracking" | CompositeJoint fails Model B by measurement (§3). The second point is right: processings added outside a joint are not cleared by `process_joinery()`. | `NodeJoint(Joint)` records every processing in `self.features`, so it stays **inside** compas_timber's clear-and-recompute tracking. It just doesn't use CompositeJoint's delegation. |
| "compas_timber 3.x requires `compas_brep >= 0.4.2`" | The 3.0.0 CHANGELOG says so, but the installed 3.0.2 metadata declares `compas_brep>=0.3.1`. | Pin `compas_brep[occ]==0.4.2` explicitly. The fillet defect (C40) is against 0.4.2. |
| "compas_timber decides the reference side from the beam's frame **and** its main/cross topology" | Confirmed, and more precisely: RS1–6 come from frame + blank (`base.py:246`), **and** `MortiseTenonJoint` picks which RS carries each processing by face incidence to the other beam (`beam_ref_side_incidence`, `mortise_tenon.py`). | The phase 0.5 matrix must vary both the drawing direction (frame) and the geometry (incidence). It can't assume one implies the other. |
| "Machining is defined against the blank" | Confirmed: `ref_frame` origin = `blank.points[1]`, so extensions move StartX (Model B: every StartX carries the +0.010 hidden extension tolerance). | C52 |
| Open question: does the post tenon enter one plate, or a shared opening across the lap line? | The spike built the **shared** version (through plate_x's lower half into plate_y's upper half), following v1's "tenoned up through the lap". In a lapped corner the plates occupy different height bands, so a shared tenon is one void, kept by the post and lost by two plates. That is exactly v2's "mortice volume kept by one member and lost by two". The single-plate version would not test that. | **Your call** (question 2). |
| Independent viewer for the phase 1 gate | design2machine's BTL Viewer is a **Windows installer** (`github.com/design2machine/BtlViewer`, `btlviewersetup.exe`). design2machine also links a **BTL Web Viewer** at `btlwebviewer.lignocam.com`. Its bundle runs `pipeline`/`shape` Web Workers and its only API path is `/api/translations`, which suggests client-side parsing. **Unverified**: confirming it means loading a file under Playwright with network logging, which would send a file to a third party if I'm wrong. | Options in question 6. Our own read-back is still required and is not a substitute. |
| Box aligned two ways → identical processings | Not yet tested. | Constraint C70, a phase 6 test. |
| Handedness: the far end of the wall is the mirror hand | Not yet tested. Note that `Beam.from_centerline` derives the frame from drawing direction and a default z-vector (`beam.py:236`), so a mirrored drawing changes the frame. | Phase 0.5 matrix. |

## 8. Decisions (2026-12-08)

| # | Decision |
|---|---|
| 1 | Emit **BTLx 2.0.0** (what compas_timber writes). CI still cross-validates against 2.4.0 (C35). |
| 2 | **Both are valid, and they are different library joints**; the carpenter chooses. Option 1 (post tenon up through B1's lap into B2) is the **normal** one and is Model B's fixture. Option 2 (tenon into B1 only) is a second library joint. **The tenon on a corner like this is typically smaller and square** in section, unlike the wide default tenon in the spike. So 2b (which way the long side faces) mostly falls away. Tenon size and corner shape for the fixture are open: see the questions below. **Tenon sizes are defined as a fraction of the timber width, so they scale with the timbers** (an intent in the rule ladder, never a fixed number). |
| 2+ | **Joint parameters (fractions, position, corner shape, rounding) are authored by the user in the joint designer and written to the library.** They are not build-time decisions. Test fixtures use placeholder values labelled `FIXTURE ONLY` (Model B: square tenon, ⅓ of the post width, centred). These are not library truth. |
| 3 | Default taken (reversible): keep local fixes for the two upstream bugs in `kernel/shims/`, each with a test that fails once upstream fixes it. A bug-report draft gets shown to the user; nothing is posted. |
| 4 | design2machine publishes **no licence** for the XSDs/PDFs (terms page empty; files carry only "© design2machine"). Default taken (reversible): don't commit them to git; fetch by URL and check SHA256 at test time. |
| 5 | Package name **`oakframe`**. |
| 6 | OK to verify the Lignocam web viewer with a test file (option b), done at phase 1. Our read-back is built regardless. |
| 7 | Done: skills and plugins installed in `.claude/`. |

## Original questions

1. **Which BTLx version does your Hundegger import accept?** (2.0.0 is what compas writes.)
2. **Model B tenon**: (a) shared opening through both plates (as spiked), or wholly in
   one plate? (b) Which way does it run, across B1 or across B2? Is that a role/lap rule
   (e.g. it follows the lower plate) or always the carpenter's choice?
3. **Shims vs fork**: OK to carry local-space patches for the two upstream defects (with
   canary tests), and report them upstream?
4. **Licence**: may the design2machine XSD/PDF be committed to your repo, or should they
   stay fetched-and-hashed at test time?
5. **Package name** in place of `oakframe`.
6. **Independent viewer** for the phase 1 gate: (a) you check the files in the Windows BTL
   Viewer, (b) I verify that the Lignocam web viewer is client-side (one test file, with a
   network log, needs your OK since a file may reach a third party) and then drive it
   headless, or (c) both. Our read-back is built either way.
7. **Skills**: none of the seven are installed in this cloud container, and anything installed
   under `~/.claude` here is lost when the container is reclaimed. Options: commit them to the
   project's `.claude/skills/` (they version with the code, as v2 asks for the four
   project skills), or add install steps to the environment's setup script.

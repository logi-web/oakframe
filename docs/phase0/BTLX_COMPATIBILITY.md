# BTLx 2.0.0 vs 2.4.0: compatibility for what compas_timber 3.0.2 writes

Sources (official, design2machine):
- https://design2machine.com/btlx/documentation2/BTLx_2_0_0.html (generated schema docs, 2.0.0)
- https://design2machine.com/btlx/documentation24/BTLx_2_4_0.html (generated schema docs, 2.4.0)
- https://www.design2machine.com/btlx/BTLx_2_0_0.xsd, https://www.design2machine.com/btlx/BTLx_2_4_0.xsd
- https://www.design2machine.com/btlx/BTLx_2_4_0.pdf, "History", p.3

The two HTML pages are renderings of the XSDs, with no prose compatibility notes. The
comparison below is therefore (1) the dated change comments inside the XSDs and (2) a
structural diff of every type compas_timber emits (`spike/xsddiff.py`: child order, types,
ranges, enums, defaults, minOccurs, attributes).

## Result

| Type | 2.0.0 → 2.4.0 | Does compas_timber 3.0.2 output hit it? |
|---|---|---|
| all processings (`ProcessingBaseType`) | `ProcessID` optional → **required** (XSD comment 19.07.2021, v2.1.0) | No. It always writes `ProcessID`, **always `"0"`** (see below) |
| `Mortise` | child order `Angle, Inclination, Slope` → `Angle, Slope, Inclination` (22.12.2022) | No. compas never writes Mortise `Inclination` (`mortise.py:65`) |
| `Drilling` | `DepthLimited` default `no` → **`yes`** (03.03.2022) | No. compas writes `DepthLimited` explicitly |
| `Tenon`, `Lap`, `Pocket`, `JackRafterCut`, `DoubleCut`, `SimpleScarf` | **no change** to children, types, ranges, enums or defaults | n/a |
| `Part` | new optional elements (PrincipalContour/AssociatedContour, Silhouette, Connector, CenterOfGravity); `Apertures` now optional | No |
| root `BTLx/@Version` | enumeration fixed per schema (`2.0.0` only / `2.4.0` only) | **Yes**: the version string must match the schema chosen |

The 2.4 manual history (p.3) lists, for 2.3 → 2.4: Contour (Cramp → Staple), TapeContour and
Labeling. For 2.3.x it lists Contour FaceLimited, PatternContour, Connector and Slot
MachiningLimits. None of these is a processing we use.

## Measured

- The phase 0 Model A and Model B exports validate against **2.0.0 as written**, and against
  **2.4.0 with only `Version` changed**. They don't validate against 2.4.0 as written (version
  enum).
- Negative control: a Mortise **with** `Inclination` validates under 2.0 only in 2.0 order,
  and under 2.4 only in 2.4 order. **No single file is valid under both.** A plausible but
  unverified explanation for compas omitting Mortise Inclination ("gives an error in BTL
  Viewer").

## What this means for us

1. Our processing subset is **version-neutral between 2.0 and 2.4**, provided that:
   - we never write Mortise `Inclination`, or we write it in the order for the declared version;
   - we always write `DepthLimited` (never rely on the default, which flipped);
   - we always write `ProcessID`.
2. The version is then a header choice, made once, set by what the Hundegger import accepts.
   Validate against the declared version's XSD, and in CI against both 2.0.0 and 2.4.0.
3. **Unverified: `ProcessID="0"` on every processing.** Neither the XSD nor the 2.4 manual
   defines its semantics (uniqueness, zero allowed). compas_timber's own CHANGELOG records a
   consumer asserting `processident != 0` for FreeContour and changed only FreeContour's
   default to 1. Proposal: write unique, non-zero ProcessIDs per part, and confirm with the
   viewer and the Hundegger import.
4. An inclined mortise (if a brace ever needs one) is the one place the version leaks into
   geometry. Treat it as REFUSED until the version is fixed.

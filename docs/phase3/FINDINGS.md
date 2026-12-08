# Phase 3: reference-side overlay

## What it does

The **Reference sides** button in the viewport shows each part's BTLx reference sides:
- a label lying flat on each face: `RS1` to `RS6`, plus the processings the file puts on that side;
- a blue arrow from each part's zero point along its X, which is the direction StartX is measured.

Nothing is taken from compas's idea of the sides. The backend writes the BTLx and reads it back with
`export/readback.py`. It matches each part to its drawn member by centreline (`facemap.match_part`) and places the
labels with the spec's part frame (p.5). So the overlay shows what the machine will get (C72, C80).

## What it shows for Model B (evidence/)

| Member | Side | Processings on it |
|---|---|---|
| B1 | RS3 (top) | Lap |
| B1 | RS1 (bed) | JackRafterCut, Mortise |
| B2 | RS1 (bed) | Lap, JackRafterCut, Mortise |
| P1 | a side face, not the head | Tenon |

This agrees with the phase 0.5 table and the golden file (B2 on top). `tests/test_api.py` asserts it.

Screenshots: `rs_whole.png`, `rs_corner_above.png`, `rs_corner_below.png` and `rs_wall_X.png`, produced by
`screenshot_overlay.cjs` against the live servers, with no console errors. The toggle stays on when you switch views.

## Things to know when reading it

- A label sits at the centre of the side's **plane**, which is a face of the uncut blank. Where a joint has cut that
  face away, the label can float over air or over another member's wood. For example, in wall X, B2's RS5 label
  straddles B1's lap line. The side is still that plane: BTLx measures from the blank.
- On a long face, the text runs along the part's X. Upside-down text therefore means X points the other way.
- RS numbers are for checking the export. Carpenter words for faces need the building datum (phase 4, C43).

## Shortcuts

- Label size is 80% of the face's short side. On a long face the label is up to 4× wider than it is high. Long
  processing names shrink to fit.

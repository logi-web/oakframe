# Wireframe of nodes and typed edges (design, approved 2026-12-08)

Source: the user's two sketches ("Timber frame CAD UI/UX design") and the conversation.

## Intent

Draw the frame the way it is set out: a **wireframe** of nodes joined by centrelines, each edge given a
**type** (post, beam, brace) and a material (oak). The timber grows from the edge. Moving a node moves every
timber at it. Measurements live in the CAD. A brace is set out from the corner as a triangle.

## What the user decided

- Start from a wireframe; each edge gets a type.
- A timber's size shows **only on selection**, as two typed fields: depth × thickness.
- **A brace is set out as the triangle N1–N4–N5.** N1 is the corner, N4 sits on the beam, N5 sits on the
  post. The two distances from N1 can be changed when the brace is selected, and the brace's angle follows.
- The angle can be typed too. **One of drop / run / angle is fixed with a padlock**; typing another moves
  the third.

## My calls (correctable)

- The drop starts locked. The angle is measured from the beam. Distances run centre to centre from N1.
- A node on a timber (N4, N5) is held as a distance along that timber from one of its end nodes. When a brace
  joins two such nodes on timbers that share a corner, both are measured from that corner, so the brace goes
  with the corner when the frame changes.
- The beam stays one timber through N4, and the post through N5.
- Default type from direction: vertical → post, level → beam, sloping → brace. Changeable on selection.
- Default sizes: post 200 × 200, beam 200 × 200, brace 150 × 100.
- Names: posts P1…, beams B1…, braces Br1… (B1/B2 stay the Model B plates, as in the glossary). Nodes N1….
- Model B's post now runs to the corner node on the plates' axis. Checked: the BTLx is identical to the
  golden file, because the corner joint sets the post's length.
- Saved frames from phase 4 (schema 1) are migrated: coincident ends become one node.

## Approaches considered

- **Nodes with on-edge nodes held as distances (chosen).** It's what the sketch shows, and set-out survives
  edits.
- A general constraint solver (fix any value, solve the rest). Too much machinery for what is needed now.
- Keep free timbers and only add dimension readouts. It doesn't keep ends together, so the sketch's point is
  lost.

## Not now

Other timber types (sill, tie, rafter…), materials other than oak, dimensions on unselected timbers, undo.

"""Reference-side overlay: where each BTLx reference side is, read from the exported file itself (C72),
so the viewport shows what the machine will get, not what compas meant."""

# face centre of each reference side in the part frame (x along length, y height, z width), spec p.5
def _centres(length, height, width):
    return {1: (length / 2, 0, width / 2), 2: (length / 2, height / 2, 0), 3: (length / 2, height, width / 2),
            4: (length / 2, height / 2, width), 5: (0, height / 2, width / 2), 6: (length, height / 2, width / 2)}


def part_overlay(part):
    """The six sides (world centre, outward normal, processings on it) and the part's zero point and X axis,
    which StartX is measured from."""
    l, h, w = part.length, part.height, part.width
    span = {1: min(l, w), 3: min(l, w), 2: min(l, h), 4: min(l, h), 5: min(h, w), 6: min(h, w)}  # face's short side
    sides = []
    for rs, c in _centres(part.length, part.height, part.width).items():
        local = part.to_world(c)
        sides.append({
            "rs": rs,
            "centre": [part.origin[i] + local[i] for i in range(3)],
            "normal": list(part.normal(rs)),
            "span": span[rs],
            "processings": [p.name for p in part.processings if p.ref_plane_id == rs],
        })
    return {"sides": sides, "origin": list(part.origin), "xaxis": list(part.x), "length": part.length}

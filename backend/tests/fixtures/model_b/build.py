"""Model B fixture: corner post P1, lapped plates B1 (wall X) and B2 (wall Y).
Joint values are FIXTURE ONLY (placeholders until the joint designer exists), not library truth:
B2 on top, square tenon 1/3 of the post width, centred, through B1's half and halfway into B2's.
"""
from compas.geometry import Line, Point
from compas_timber.elements import Beam
from compas_timber.model import TimberModel

from oakframe.kernel.build import MM
from oakframe.kernel.corner import CornerTenonThroughLap

POST_TOP, PLATE_Z, PLATE_LEN = 2400.0, 2500.0, 3000.0


def build(post_down=False, b1_rev=False, b2_rev=False, b1_size=(200, 200), b2_size=(200, 200), b1_z=PLATE_Z, b2_z=PLATE_Z, top_plate="b"):
    """Sizes are (width, height); *_z are axis heights. Defaults are Model B."""
    def line(a, b, rev):
        return Line(Point(*b), Point(*a)) if rev else Line(Point(*a), Point(*b))

    model = TimberModel(tolerance=MM)
    p1 = Beam.from_centerline(line((0, 0, 0), (0, 0, POST_TOP), post_down), 200, 200)
    b1 = Beam.from_centerline(line((0, 0, b1_z), (PLATE_LEN, 0, b1_z), b1_rev), *b1_size)
    b2 = Beam.from_centerline(line((0, 0, b2_z), (0, PLATE_LEN, b2_z), b2_rev), *b2_size)
    for b in (p1, b1, b2):
        model.add_element(b)
    CornerTenonThroughLap.create(model, p1, b1, b2, top_plate=top_plate)  # FIXTURE ONLY: "b"
    errors = model.process_joinery()
    if errors:
        raise RuntimeError(errors)
    return model, {"P1": p1, "B1": b1, "B2": b2}


# the two wall planes, seen from outside the building (the building sits in +X, +Y): FIXTURE ONLY until Frame2D exists
FRAMES = {
    "wall X": {"origin": [0, 0, 0], "xaxis": [1, 0, 0], "yaxis": [0, 0, 1]},
    "wall Y": {"origin": [0, 0, 0], "xaxis": [0, -1, 0], "yaxis": [0, 0, 1]},
}


def document():
    """Model B as a wireframe: corner N1 on the plates' axis, the post up to it from its foot, the plates out from it.
    Same timbers and joint as build(); the post's centreline runs to N1 and the joint sets its length (the BTLx is
    identical, checked by test_model_b_document_exports_the_golden_file)."""
    from oakframe.datum.frame2d import Frame2D
    from oakframe.members.member import JointRef
    from oakframe.persistence.document import Document

    doc = Document(frames=[Frame2D(n, tuple(f["origin"]), tuple(f["xaxis"]), tuple(f["yaxis"])) for n, f in FRAMES.items()])
    corner = {"node": doc.add_node((0, 0, PLATE_Z))}  # N1, as in the user's sketch
    p1 = doc.add_edge({"point": (0, 0, 0)}, corner, "post")
    b1 = doc.add_edge(corner, {"point": (PLATE_LEN, 0, PLATE_Z)}, "beam")
    b2 = doc.add_edge(corner, {"point": (0, PLATE_LEN, PLATE_Z)}, "beam")
    doc.joints.append(JointRef("CornerTenonThroughLap", (p1.id, b1.id, b2.id), {"top_plate": "b"}))  # FIXTURE ONLY
    return doc

"""Build the compas model from the frame document. Joint failures are collected per member, never raised:
the viewport shows those members red (C40)."""
from compas.geometry import Line, Point
from compas_timber.elements import Beam
from compas_timber.model import TimberModel

from .build import MM
from .corner import CornerTenonThroughLap

JOINTS = {"CornerTenonThroughLap": CornerTenonThroughLap}  # the only kinds a document may name


def build_model(doc):
    """Returns (model, {member id: beam}, {member id: [failure messages]})."""
    model = TimberModel(tolerance=MM)
    beams, failures = {}, {}
    for m in doc.members:
        beams[m.id] = Beam.from_centerline(Line(Point(*m.start), Point(*m.end)), m.width, m.height)
        model.add_element(beams[m.id])
    by_beam = {id(b): k for k, b in beams.items()}
    for j in doc.joints:
        try:
            JOINTS[j.kind].create(model, *(beams[k] for k in j.members), **j.params)
        except Exception as e:  # a joint that can't even be set up (bad parameters, wrong shape): its members go red
            for k in j.members:
                failures.setdefault(k, []).append(f"{j.kind}: {e}")
    for e in model.process_joinery():
        for b in e.beams or []:
            failures.setdefault(by_beam[id(b)], []).append(f"{type(e.joint).__name__}: {e.debug_info}")
    return model, beams, failures

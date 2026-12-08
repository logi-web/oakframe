"""Build the compas model from the frame document. Joint failures are collected per member, never raised:
the viewport shows those members red (C40)."""
from compas.geometry import Line, Point
from compas_timber.elements import Beam
from compas_timber.errors import BeamJoiningError
from compas_timber.model import TimberModel

from .build import MM
from .corner import CornerTenonThroughLap

JOINTS = {"CornerTenonThroughLap": CornerTenonThroughLap}  # the only kinds a document may name


def build_model(doc):
    """Returns (model, {member id: beam}, {member id: [failure messages]})."""
    model = TimberModel(tolerance=MM)
    beams, failures = {}, {}
    for m in doc.timbers():
        beams[m.id] = Beam.from_centerline(Line(Point(*m.start), Point(*m.end)), m.width, m.height)
        model.add_element(beams[m.id])
    by_beam = {id(b): k for k, b in beams.items()}
    for j in doc.joints:
        try:
            JOINTS[j.kind].create(model, *(beams[k] for k in j.members), **j.params)
        except Exception as e:  # a joint that can't even be set up (bad parameters, wrong shape): its members go red
            for k in j.members:
                failures.setdefault(k, []).append(f"{j.kind}: {e}")
    for e in _process_joinery(model):
        for b in e.beams or []:
            failures.setdefault(by_beam[id(b)], []).append(f"{type(e.joint).__name__}: {e.debug_info}")
    return model, beams, failures


def _process_joinery(model):
    """compas's process_joinery (model.py:692-740) in the same order (clear all, extend all, then all features),
    but catching every exception per joint: compas lets some escape (a ValueError from a joint's setup, a TypeError
    from LLapJoint on parallel plates), and one escaping would stop the frame being served at all (C82)."""
    errors, extended = [], []
    for joint in model.joints:
        joint.clear_extensions()
        joint.clear_features()
    for joint in model.joints:
        try:
            joint.check_elements_compatibility(joint.elements)
            joint.add_extensions()
            extended.append(joint)
        except Exception as e:
            errors.append(e if isinstance(e, BeamJoiningError) else BeamJoiningError(joint.elements, joint, debug_info=str(e)))
    for joint in extended:
        try:
            joint.add_features()
        except Exception as e:
            errors.append(e if isinstance(e, BeamJoiningError) else BeamJoiningError(joint.elements, joint, debug_info=str(e)))
    return errors

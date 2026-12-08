"""Build one stock compas_timber joint between drawn members and write BTLx. Kernel is the only compas importer."""
from compas.geometry import Line, Point
from compas.tolerance import Tolerance
from compas_timber import connections
from compas_timber.elements import Beam
from compas_timber.fabrication import BTLxWriter
from compas_timber.model import TimberModel

MM = Tolerance(unit="MM", absolute=1e-6)  # C20: the default unit "M" makes the writer scale x1000


def build_btlx(joint_name, members, **joint_kwargs):
    """members: objects with start, end, width, height. Returns (btlx_xml, {index: compas ref_side normals})."""
    model = TimberModel(tolerance=MM)
    beams = []
    for m in members:
        beam = Beam.from_centerline(Line(Point(*m.start), Point(*m.end)), m.width, m.height)  # default section, as drawn
        model.add_element(beam)
        beams.append(beam)
    getattr(connections, joint_name).create(model, *beams, **joint_kwargs)
    errors = model.process_joinery()
    if errors:
        raise RuntimeError(f"joinery errors: {[str(e) for e in errors]}")
    xml = write_btlx(model)
    normals = {i: [tuple(f.normal) for f in b.ref_sides] for i, b in enumerate(beams)}
    return xml, normals


def write_btlx(model):
    """BTLx of the whole model. Call before any geometry is computed (C31); fails on any writer error (C30)."""
    writer = BTLxWriter()
    xml = writer.model_to_xml(model)
    if writer.errors:
        raise RuntimeError(f"writer errors (C30): {writer.errors}")
    return xml

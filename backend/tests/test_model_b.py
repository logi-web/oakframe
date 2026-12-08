"""Phase 1: Model B (P1, B1, B2) corner post tenon through lap, exported headless."""
import itertools
from itertools import product
from pathlib import Path
from types import SimpleNamespace

import pytest
from compas.data import json_dumps, json_loads
from compas.geometry import Box, Frame, Point
from compas_brep import Brep
from compas_timber.fabrication import BTLxWriter
from fixtures.model_b.build import build
from lxml import etree

from oakframe.export.canonical import canonicalise
from oakframe.export.readback import read
from oakframe.facemap.matrix import match_part, word
from oakframe.kernel import CornerTenonThroughLap
from oakframe.kernel.build import MM
from oakframe.kernel.shims import mortise_start_depth, tenon_trim

XSD = Path(__file__).parents[2] / "vendor/btlx/local_btlx_2_0_0.xsd"
T = round(200 / 3, 3)  # FIXTURE ONLY tenon side

WORDS = {  # world direction -> carpenter word, near corner (as facemap/table.py)
    "P1": {(0, -1, 0): "outside of wall X", (0, 1, 0): "inside of wall X", (-1, 0, 0): "outside of wall Y",
           (1, 0, 0): "inside of wall Y", (0, 0, -1): "foot", (0, 0, 1): "head"},
    "B1": {(0, 0, 1): "top", (0, 0, -1): "bed", (0, -1, 0): "outside", (0, 1, 0): "inside", (-1, 0, 0): "corner end", (1, 0, 0): "far end"},
    "B2": {(0, 0, 1): "top", (0, 0, -1): "bed", (-1, 0, 0): "outside", (1, 0, 0): "inside", (0, -1, 0): "corner end", (0, 1, 0): "far end"},
}
SIDE_FACES = {"inside of wall X", "outside of wall X", "inside of wall Y", "outside of wall Y"}
ANY_LONG_FACE = {"top", "bed", "inside", "outside"}
SPEC = {  # (member, processing) -> (face words allowed, end, drawing-independent parameters)
    ("P1", "Tenon"): (SIDE_FACES, "head", {"StartDepth": T, "Length": T, "Width": T, "Height": 150.0}),  # square: any side face
    ("B1", "Lap"): ({"top"}, "corner end", {"Length": 200.0, "Width": 200.0, "Depth": 100.0}),
    ("B1", "JackRafterCut"): (ANY_LONG_FACE, "corner end", {"Angle": 90.0, "Inclination": 90.0}),
    ("B1", "Mortise"): ({"bed"}, "corner end", {"StartDepth": 0.0, "Depth": 100.0, "Length": T, "Width": T}),
    ("B2", "Lap"): ({"bed"}, "corner end", {"Length": 200.0, "Width": 200.0, "Depth": 100.0}),
    ("B2", "JackRafterCut"): (ANY_LONG_FACE, "corner end", {"Angle": 90.0, "Inclination": 90.0}),
    ("B2", "Mortise"): ({"bed"}, "corner end", {"StartDepth": 100.0, "Depth": 50.0, "Length": T, "Width": T}),  # from B2's lap floor (spec p.56)
}
DRAWINGS = list(product((False, True), repeat=3))
DRAWING_IDS = ["post %s, B1 %s, B2 %s" % tuple("rev" if x else "fwd" for x in d) for d in DRAWINGS]


def export(model):
    w = BTLxWriter()
    xml = w.model_to_xml(model)
    assert not w.errors  # C30
    return xml


@pytest.mark.parametrize("drawing", DRAWINGS, ids=DRAWING_IDS)
def test_faces_ends_and_values_in_every_drawing(drawing):
    model, beams = build(*drawing)
    names = list(beams)
    lines = [SimpleNamespace(start=tuple(b.centerline.start), end=tuple(b.centerline.end)) for b in beams.values()]
    seen = []
    for part in read(export(model)):
        n = names[match_part(part, lines)]
        for p in part.processings:
            faces, end, values = SPEC[(n, p.name)]
            assert word(WORDS[n], part.normal(p.ref_plane_id)) in faces, (n, p)
            assert word(WORDS[n], part.end_toward(p.start_x)) == end, (n, p)
            assert {k: round(float(p.params[k]), 3) for k in values} == values, (n, p.name)
            seen.append((n, p.name))
    assert sorted(seen) == sorted(SPEC)  # each exactly once (C36)


def _shims():
    tenon_trim.install()
    mortise_start_depth.install()


VARIANTS = {  # name -> build() keyword arguments: sizes and heights the joint must handle, not just Model B
    "model B": {},
    "deeper top plate": dict(b2_size=(200, 300), b2_z=2550),
    "both plates deeper": dict(b1_size=(200, 300), b1_z=2550, b2_size=(200, 300), b2_z=2550),
    "top plate set higher": dict(b2_z=2550),
    "B1 on top": dict(top_plate="a"),
}


@pytest.mark.parametrize("drawing", DRAWINGS, ids=DRAWING_IDS)
@pytest.mark.parametrize("variant", VARIANTS)
def test_corner_is_solid_wood_with_no_clash(variant, drawing):
    """Inside the corner block every cubic mm is wood, and owned by exactly one member: the laps
    complement each other and the tenon fills both mortises. A misplaced mortise or a tenon in solid
    wood shows up as 100,000+ mm3 of air or clash."""
    _shims()
    _, b = build(*drawing, **VARIANTS[variant])
    g = {k: v.geometry for k, v in b.items()}
    for x, y in itertools.combinations(g, 2):
        assert sum(r.volume for r in Brep.from_boolean_intersection(g[x], g[y]) or []) < 1.0, (x, y)
    beds = [v.centerline.start[2] - v.height / 2 for k, v in b.items() if k != "P1"]
    tops = [v.centerline.start[2] + v.height / 2 for k, v in b.items() if k != "P1"]
    z0, z1 = min(beds), max(tops)
    block = Brep.from_box(Box(200, 200, z1 - z0, Frame(Point(0, 0, (z0 + z1) / 2), [1, 0, 0], [0, 1, 0])))
    filled = sum(r.volume for gg in g.values() for r in Brep.from_boolean_intersection(gg, block) or [])
    # slack: compas's drawn-lap clearance (~0.1 mm over the lap faces, 3.8k-5.3k mm3 here); the smallest
    # real misfit (tenon short or mortise misplaced by half the top plate's wood) is over 100k mm3
    assert abs(filled - 200 * 200 * (z1 - z0)) < 10000, filled - 200 * 200 * (z1 - z0)


def test_volumes_match_hand_calculation():
    _shims()
    _, b = build()
    s = 200 / 3
    expect = {"P1": 200 * 200 * 2400 + s * s * 150,
              "B1": 200 * 200 * 3100 - 200 * 200 * 100 - s * s * 100,
              "B2": 200 * 200 * 3100 - 200 * 200 * 100 - s * s * 50}
    # measured residuals: P1 +400 (0.01 mm hidden extension, C52), plates -3779 (compas's drawn-lap clearance)
    known = {"P1": 400.0, "B1": -3778.8, "B2": -3778.8}
    for k, v in b.items():
        assert abs(v.geometry.volume - expect[k] - known[k]) < 100, (k, v.geometry.volume - expect[k])


def test_xsd_valid():
    if not XSD.exists():
        pytest.fail(f"{XSD} missing: run vendor/btlx/fetch.sh (C32)")
    schema = etree.XMLSchema(etree.parse(str(XSD), etree.XMLParser(no_network=True, resolve_entities=False)))
    xml = export(build()[0])
    for text in (xml, canonicalise(xml)):  # the canonical form becomes the golden file, so it must be valid too
        assert schema.validate(etree.fromstring(text.encode())), schema.error_log


def test_export_is_deterministic():
    assert canonicalise(export(build()[0])) == canonicalise(export(build()[0]))


def test_second_solve_changes_nothing():
    model, _ = build()
    first = canonicalise(export(model))
    assert not model.process_joinery()
    assert canonicalise(export(model)) == first  # C77: features recorded, not duplicated or lost


def test_saved_model_reloads_and_exports_the_same():
    model, _ = build()
    first = canonicalise(export(model))
    loaded = json_loads(json_dumps(model))
    loaded._tolerance = MM  # the save format does not keep the model's tolerance: persistence must restore it (C20)
    assert not loaded.process_joinery()
    assert canonicalise(export(loaded)) == first


def test_top_plate_lower_than_other_plate_refused():
    with pytest.raises(RuntimeError, match="must not sit lower"):
        build(b1_size=(200, 300), b1_z=2550)  # the "lower" plate B1 would stand 100 mm above the top plate


@pytest.mark.parametrize("bad", [dict(top_plate="A"), dict(tenon_fraction=0), dict(tenon_into_top=1.2)])
def test_bad_parameters_refused(bad):
    with pytest.raises(ValueError):
        CornerTenonThroughLap(**bad)

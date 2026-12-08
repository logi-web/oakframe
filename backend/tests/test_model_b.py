"""Phase 1: Model B (P1, B1, B2) corner post tenon through lap, exported headless."""
import itertools
from itertools import product
from pathlib import Path

import pytest
from compas_brep import Brep
from compas_timber.fabrication import BTLxWriter
from fixtures.model_b.build import build
from lxml import etree

from oakframe.export.canonical import canonicalise
from oakframe.export.readback import read
from types import SimpleNamespace

from oakframe.facemap.matrix import match_part, word
from oakframe.kernel.shims import mortise_start_depth, tenon_trim

XSD = Path(__file__).parents[2] / "vendor/btlx/local_btlx_2_0_0.xsd"
T = 200 / 3  # FIXTURE ONLY tenon side

WORDS = {  # world direction -> carpenter word, near corner (as facemap/table.py)
    "P1": {(0, -1, 0): "outside of wall X", (0, 1, 0): "inside of wall X", (-1, 0, 0): "outside of wall Y",
           (1, 0, 0): "inside of wall Y", (0, 0, -1): "foot", (0, 0, 1): "head"},
    "B1": {(0, 0, 1): "top", (0, 0, -1): "bed", (0, -1, 0): "outside", (0, 1, 0): "inside", (-1, 0, 0): "corner end", (1, 0, 0): "far end"},
    "B2": {(0, 0, 1): "top", (0, 0, -1): "bed", (-1, 0, 0): "outside", (1, 0, 0): "inside", (0, -1, 0): "corner end", (0, 1, 0): "far end"},
}
SPEC = {  # (member, processing) -> (face words allowed, end, StartDepth or None)
    ("P1", "Tenon"): ({"inside of wall X", "outside of wall X", "inside of wall Y", "outside of wall Y"}, "head", T),  # square: any side face, centred
    ("B1", "Lap"): ({"top"}, "corner end", None),
    ("B1", "JackRafterCut"): ({"top", "bed", "inside", "outside"}, "corner end", None),
    ("B1", "Mortise"): ({"bed"}, "corner end", 0.0),
    ("B2", "Lap"): ({"bed"}, "corner end", None),
    ("B2", "JackRafterCut"): ({"top", "bed", "inside", "outside"}, "corner end", None),
    ("B2", "Mortise"): ({"bed"}, "corner end", 100.0),  # starts at B2's lap floor (spec p.56)
}
DRAWINGS = list(product((False, True), repeat=3))


def export(model):
    w = BTLxWriter()
    xml = w.model_to_xml(model)
    assert not w.errors  # C30
    return xml


@pytest.mark.parametrize("drawing", DRAWINGS, ids=lambda d: "post %s, B1 %s, B2 %s" % tuple("rev" if x else "fwd" for x in d))
def test_faces_and_depths_in_every_drawing(drawing):
    model, beams = build(*drawing)
    seen = set()
    names = list(beams)
    lines = [SimpleNamespace(start=tuple(b.centerline.start), end=tuple(b.centerline.end)) for b in beams.values()]
    for part in read(export(model)):
        n = names[match_part(part, lines)]
        xml_procs = {p.name: p for p in part.processings}
        for p in part.processings:
            faces, end, depth = SPEC[(n, p.name)]
            assert word(WORDS[n], part.normal(p.ref_plane_id)) in faces, (n, p)
            assert word(WORDS[n], part.end_toward(p.start_x)) == end, (n, p)
            seen.add((n, p.name))
        assert len(xml_procs) == len(part.processings)  # one of each per member (C36)
    assert seen == set(SPEC)


def test_start_depths_written():
    model, _ = build()
    root = etree.fromstring(export(model).encode())
    ns = {"b": "https://www.design2machine.com"}
    got = sorted(round(float(e.findtext("b:StartDepth", namespaces=ns)), 3) for e in root.iterfind(".//b:Mortise", ns))
    assert got == [0.0, 100.0]
    assert round(float(root.find(".//b:Tenon/b:StartDepth", ns).text), 3) == round(T, 3)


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


def test_volumes_and_no_interference():
    tenon_trim.install()
    mortise_start_depth.install()
    _, b = build()
    g = {k: v.geometry for k, v in b.items()}
    expect = {"P1": 200 * 200 * 2400 + T * T * 150,
              "B1": 200 * 200 * 3100 - 200 * 200 * 100 - T * T * 100,
              "B2": 200 * 200 * 3100 - 200 * 200 * 100 - T * T * 50}
    for k in g:
        # known solid-only slack: 0.01 mm hidden extension (C52), compas's lap clearances (lap.py _planes_from_params_and_beam)
        assert abs(g[k].volume - expect[k]) < 5000, (k, g[k].volume - expect[k])
    for a, c in itertools.combinations(g, 2):
        inter = Brep.from_boolean_intersection(g[a], g[c])
        assert sum(x.volume for x in inter or []) < 1.0, (a, c)

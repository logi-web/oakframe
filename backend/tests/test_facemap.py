"""Phase 0.5 face-mapping matrix as tests. The spec is oakframe/facemap/table.py."""
from pathlib import Path

import pytest
from lxml import etree

from oakframe.facemap.matrix import judge, run_case, word
from oakframe.facemap.table import CASES

XSD = Path(__file__).parents[2] / "vendor/btlx/local_btlx_2_0_0.xsd"
RESULTS = {c.name: run_case(c) for c in CASES}
ROWS = judge([r for rows, _ in RESULTS.values() for r in rows])
LAPS = [c for c in CASES if c.group == "corner lap"]


@pytest.mark.parametrize("case", [c for c in CASES if c.group != "corner lap"], ids=lambda c: c.name)
def test_faces_match_spec(case):
    bad = [r for r in ROWS if r.case == case.name and not r.ok]
    assert not bad, bad


@pytest.mark.parametrize("case", LAPS, ids=lambda c: c.name)
def test_corner_end_cuts_match_spec(case):
    bad = [r for r in ROWS if r.case == case.name and r.processing == "JackRafterCut" and not r.ok]
    assert not bad, bad


def _lap_faces(rows):
    return {r.member: (r.face, r.at) for r in rows if r.processing == "Lap"}


def _drawn_from_corner(member):
    d = [b - a for a, b in zip(member.start, member.end)]
    n = sum(c * c for c in d) ** 0.5
    return word(member.words, [c / n for c in d]) == "far end"


@pytest.mark.parametrize("case", LAPS, ids=lambda c: c.name)
def test_known_defect_lap_side_follows_drawing_direction(case):
    """Canary for FINDINGS 0.5 F1: LLapJoint picks the lapped face from a.direction x b.direction
    (lap_joint.py:92-103), so which plate ends up on top depends on how the plates were drawn.
    Fails if compas changes this; re-run the matrix and re-read the finding before touching it."""
    b1, b2 = case.members
    b1_on_bottom = _lap_faces(RESULTS[case.name][0])["B1"][0] == "top"
    near = case.name.split("| ")[1].startswith("near")
    assert b1_on_bottom == ((_drawn_from_corner(b1) == _drawn_from_corner(b2)) == near)


@pytest.mark.parametrize("case", LAPS, ids=lambda c: c.name)
def test_either_top_plate_reachable_in_every_drawing(case):
    """The carpenter chooses the top plate (decided 2026-12-08), so both choices must be reachable
    through flip_lap_side whichever way the plates were drawn. The spec's (B2 on top) is one of them."""
    want = {e.member: (e.face, e.at) for e in case.expect if e.processing == "Lap"}
    other = {"B1": ("bed", "corner end"), "B2": ("top", "corner end")}
    got = [_lap_faces(run_case(case, flip_lap_side=f)[0]) for f in (False, True)]
    assert want in got and other in got


def test_every_export_is_xsd_valid():
    if not XSD.exists():
        pytest.fail(f"{XSD} missing: run vendor/btlx/fetch.sh (C32: never skip XSD validation)")
    schema = etree.XMLSchema(etree.parse(str(XSD), etree.XMLParser(no_network=True, resolve_entities=False)))
    bad = [name for name, (_, xml) in RESULTS.items() if not schema.validate(etree.fromstring(xml.encode()))]
    assert not bad, bad

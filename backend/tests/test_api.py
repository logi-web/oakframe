import pytest
from compas_timber.errors import FeatureApplicationError
from compas_timber.fabrication import Mortise
from fastapi.testclient import TestClient
from fixtures.model_b.build import FRAMES, build, document
from test_golden import GOLDEN

from oakframe.api.app import Store, create_app
from oakframe.export.canonical import canonicalise
from oakframe.kernel.build import write_btlx
from oakframe.kernel.mesh import member_mesh
from oakframe.kernel.model import build_model
from oakframe.persistence.document import Document


@pytest.fixture
def api(tmp_path):
    path = tmp_path / "frame.json"
    return path, TestClient(create_app(Store(str(path), document)))


@pytest.fixture(scope="module")
def scene(tmp_path_factory):
    path = tmp_path_factory.mktemp("s") / "frame.json"
    _, members = build()
    return members, TestClient(create_app(Store(str(path), document))).get("/api/scene").json()


def by_name(s):
    return {m["name"]: m for m in s["members"]}


def test_model_b_document_exports_the_golden_file():
    """The drawing path (document -> kernel) and the fixture path produce the same BTLx, byte for byte."""
    model, _, failures = build_model(document())
    assert not failures
    assert canonicalise(write_btlx(model)) == GOLDEN.read_text()


def test_scene_has_every_member_and_frame(scene):
    _, s = scene
    assert [m["name"] for m in s["members"]] == ["P1", "B1", "B2"]
    assert [f["name"] for f in s["frames"]] == list(FRAMES)
    assert s["export_error"] is None and not any(m["failures"] for m in s["members"])


def test_meshes_are_the_cut_solids(scene):
    """The triangles enclose exactly the solid with its joinery: a missing tenon or lap shows as a volume error."""
    members, s = scene
    for m in s["members"]:
        p, t = m["positions"], m["triangles"]
        v = [p[i:i + 3] for i in range(0, len(p), 3)]
        vol = 0.0
        for a, b, c in (t[i:i + 3] for i in range(0, len(t), 3)):
            (ax, ay, az), (bx, by, bz), (cx, cy, cz) = v[a], v[b], v[c]
            vol += (ax * (by * cz - bz * cy) - ay * (bx * cz - bz * cx) + az * (bx * cy - by * cx)) / 6
        assert vol == pytest.approx(members[m["name"]].geometry.volume, abs=1.0), m["name"]
        assert m["edges"]


def test_a_cut_that_fails_is_reported(monkeypatch):
    """compas swallows a failed cut into debug_info and draws the beam without it (C40): the viewport must hear of it."""
    def fail(self, geometry, beam):
        raise FeatureApplicationError(None, geometry, "test: mortise refused")
    monkeypatch.setattr(Mortise, "apply", fail)  # Mortise, not Lap: the laps are LapProxy objects
    _, members = build()
    assert member_mesh(members["B1"])["failures"]
    assert not member_mesh(members["P1"])["failures"]  # the post has no mortise


def test_overlay_puts_each_processing_on_the_right_face(scene):
    """Read from the exported BTLx: the lap is cut from B1's top and B2's bed, both mortises enter from the bed,
    and the tenon is on a side face of the post (phase 0.5 table, B2 on top)."""
    _, s = scene
    down, up = [0, 0, -1], [0, 0, 1]
    want = {("B1", "Lap"): up, ("B2", "Lap"): down, ("B1", "Mortise"): down, ("B2", "Mortise"): down}
    seen = {}
    for m in s["members"]:
        o = m["overlay"]
        assert sorted(x["rs"] for x in o["sides"]) == [1, 2, 3, 4, 5, 6]
        for side in o["sides"]:
            for p in side["processings"]:
                seen[(m["name"], p)] = [round(c, 6) + 0.0 for c in side["normal"]]
    for k, n in want.items():
        assert seen[k] == n, k
    assert seen[("P1", "Tenon")][2] == 0  # a side face, not the head


def test_draw_a_timber_and_it_is_saved(api):
    path, c = api
    s = c.post("/api/members", json={"start": [3000, 0, 0], "end": [3000, 0, 2400], "width": 200, "height": 200}).json()
    assert by_name(s)["P2"]["end"] == [3000, 0, 2400]  # vertical, so a post, numbered after P1
    reopened = TestClient(create_app(Store(str(path), document))).get("/api/scene").json()
    assert [m["name"] for m in reopened["members"]] == ["P1", "B1", "B2", "P2"]


def test_two_timbers_in_a_line_both_get_their_overlay(api):
    _, c = api
    s = c.post("/api/members", json={"start": [3000, 0, 2500], "end": [6000, 0, 2500], "width": 200, "height": 200}).json()
    assert s["export_error"] is None and by_name(s)["B3"]["overlay"] and by_name(s)["B1"]["overlay"]


def test_moving_a_timber_out_of_its_joint_shows_red_and_does_not_crash(api):
    _, c = api
    b1 = by_name(c.get("/api/scene").json())["B1"]
    s = c.patch(f"/api/members/{b1['id']}", json={"start": [0, 0, 3500], "end": [3000, 0, 3500]}).json()
    assert by_name(s)["B1"]["failures"]  # the corner joint can no longer be made
    assert by_name(s)["B1"]["start"] == [0, 0, 3500]


def test_section_change_keeps_the_joint(api):
    _, c = api
    b2 = by_name(c.get("/api/scene").json())["B2"]
    s = c.patch(f"/api/members/{b2['id']}", json={"height": 300}).json()  # the deeper-top-plate case phase 1 tested
    assert by_name(s)["B2"]["height"] == 300
    assert s["export_error"] is None


def test_deleting_a_member_drops_its_joint_and_never_reuses_its_id(api):
    path, c = api
    p1 = by_name(c.get("/api/scene").json())["P1"]
    s = c.delete(f"/api/members/{p1['id']}").json()
    assert [m["name"] for m in s["members"]] == ["B1", "B2"]
    assert not any(m["failures"] for m in s["members"])
    assert Document.from_json(path.read_text()).joints == []
    s = c.post("/api/members", json={"start": [0, 0, 0], "end": [0, 0, 2400], "width": 200, "height": 200}).json()
    assert by_name(s)["P1"]["id"] != p1["id"]


@pytest.mark.parametrize("body", [
    {"start": [0, 0, 0], "end": [0, 0, 10], "width": 200, "height": 200},    # too short
    {"start": [0, 0, 0], "end": [0, 0, 2400], "width": 0, "height": 200},    # no section
    {"start": [0, 0, 0], "end": [0, 0, 1e9], "width": 200, "height": 200},   # off the site
    {"start": [0, 0], "end": [0, 0, 2400], "width": 200, "height": 200},     # not a point
])
def test_bad_timbers_refused(api, body):
    path, c = api
    before = path.read_text()
    assert c.post("/api/members", json=body).status_code == 422
    assert path.read_text() == before


def test_unknown_member_and_bad_edit_refused(api):
    path, c = api
    assert c.delete("/api/members/nope").status_code == 404
    b1 = by_name(c.get("/api/scene").json())["B1"]
    before = path.read_text()
    assert c.patch(f"/api/members/{b1['id']}", json={"end": [10, 0, 2500]}).status_code == 422  # 10 mm long
    assert path.read_text() == before


def test_document_round_trip_and_unknown_schema():
    doc = document()
    assert Document.from_json(doc.to_json()) == doc
    with pytest.raises(ValueError):
        Document.from_json(doc.to_json().replace('"schema": 1', '"schema": 99'))


@pytest.mark.parametrize("name,change", [
    ("B1", {"end": [3000, 0, 3000]}),          # a sloping plate
    ("B1", {"end": [0, 0, 5500]}),             # a plate stood up
    ("P1", {"end": [2400, 0, 0]}),             # a post laid down
    ("B2", {"end": [3000, 0, 2500]}),          # B2 on top of B1
    ("P1", {"end": [500, 0, 2600]}),           # a leaning post: the joint isn't written for it
    ("B1", {"end": [2121, 2121, 2500]}),       # plates not square in plan
])
def test_an_edit_that_breaks_the_joint_never_locks_the_frame(api, name, change):
    """Phase 4 review finding 1: these used to raise out of process_joinery after the edit was saved, so the frame
    could never be opened again. Now the joint's members go red and the frame still opens, also after a restart."""
    path, c = api
    m = by_name(c.get("/api/scene").json())[name]
    r = c.patch(f"/api/members/{m['id']}", json=change)
    assert r.status_code == 200
    assert by_name(r.json())[name]["failures"]
    assert TestClient(create_app(Store(str(path), document))).get("/api/scene").status_code == 200


def test_two_timbers_on_top_of_each_other_cost_only_their_own_overlay(api):
    _, c = api
    body = {"start": [3000, 0, 0], "end": [3000, 0, 2400], "width": 200, "height": 200}
    c.post("/api/members", json=body)
    s = c.post("/api/members", json=body).json()
    assert s["export_error"] is None
    assert by_name(s)["B1"]["overlay"] and by_name(s)["P1"]["overlay"]
    assert by_name(s)["P2"]["overlay"] is None and by_name(s)["P3"]["overlay"] is None


def test_an_edit_that_cannot_be_saved_changes_nothing(api, monkeypatch):
    path, c = api
    before = c.get("/api/scene").json()
    monkeypatch.setattr(Document, "save", lambda self, p: (_ for _ in ()).throw(OSError("disk full")))
    with pytest.raises(OSError):
        c.post("/api/members", json={"start": [3000, 0, 0], "end": [3000, 0, 2400], "width": 200, "height": 200})
    monkeypatch.undo()
    assert c.get("/api/scene").json() == before

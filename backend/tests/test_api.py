import math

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


def post(c, a, b, **kw):
    return c.post("/api/edges", json={"a": a, "b": b, **kw})


def node(s, name):
    return next(n for n in s["nodes"] if n["name"] == name)


def test_model_b_is_a_wireframe(scene):
    _, s = scene
    corner = node(s, "N1")
    m = by_name(s)
    assert corner["point"] == [0, 0, 2500]
    assert m["P1"]["b"] == m["B1"]["a"] == m["B2"]["a"] == corner["id"]  # all three timbers meet at N1
    assert [m[k]["type"] for k in ("P1", "B1", "B2")] == ["post", "beam", "beam"]


def test_draw_a_timber_and_it_is_saved(api):
    path, c = api
    s = post(c, {"point": [3000, 0, 0]}, {"point": [3000, 0, 2500]}).json()
    assert by_name(s)["P2"]["type"] == "post" and by_name(s)["P2"]["end"] == [3000, 0, 2500]
    reopened = TestClient(create_app(Store(str(path), document))).get("/api/scene").json()
    assert [m["name"] for m in reopened["members"]] == ["P1", "B1", "B2", "P2"]


def test_a_timber_drawn_to_a_node_shares_it_and_moves_with_it(api):
    _, c = api
    s = c.get("/api/scene").json()
    b1_end = by_name(s)["B1"]["b"]
    s = post(c, {"point": [3000, 0, 0]}, {"node": b1_end}).json()
    assert by_name(s)["P2"]["b"] == b1_end
    s = c.patch(f"/api/nodes/{b1_end}", json={"point": [3500, 0, 2500]}).json()
    assert by_name(s)["B1"]["end"] == [3500, 0, 2500] and by_name(s)["P2"]["end"] == [3500, 0, 2500]


def brace(c):
    """Br1 from P1 600 below the corner to B1 600 along it, drawn as a carpenter would: by clicking on the timbers."""
    m = by_name(c.get("/api/scene").json())
    return post(c, {"on": m["P1"]["id"], "point": [0, 0, 1900]}, {"on": m["B1"]["id"], "point": [600, 0, 2500]}).json()


def test_a_brace_is_set_out_from_the_corner(api):
    _, c = api
    s = brace(c)
    br = by_name(s)["Br1"]
    assert br["type"] == "brace" and (br["depth"], br["thickness"]) == (150, 100)
    assert br["brace"]["drop"] == pytest.approx(600) and br["brace"]["run"] == pytest.approx(600)
    assert br["brace"]["angle"] == pytest.approx(45) and br["brace"]["lock"] == "drop"
    # both brace nodes are measured from the corner N1, so the brace goes with the corner
    corner = node(s, "N1")["id"]
    assert all(n["origin"] == corner for n in s["nodes"] if n["on"])
    s = c.patch(f"/api/nodes/{corner}", json={"point": [0, 0, 2700]}).json()
    assert by_name(s)["Br1"]["start"] == pytest.approx([0, 0, 2100]) and by_name(s)["Br1"]["brace"]["drop"] == pytest.approx(600)


def test_brace_padlocks(api):
    _, c = api
    br = by_name(brace(c))["Br1"]
    url = f"/api/edges/{br['id']}/brace"
    b = by_name(c.patch(url, json={"angle": 50}).json())["Br1"]["brace"]       # drop locked: the run follows
    assert b["drop"] == pytest.approx(600) and b["angle"] == pytest.approx(50)
    assert b["run"] == pytest.approx(600 / math.tan(math.radians(50)))
    c.patch(url, json={"lock": "run"})
    b = by_name(c.patch(url, json={"drop": 700}).json())["Br1"]["brace"]        # run locked: the angle follows
    assert b["run"] == pytest.approx(600 / math.tan(math.radians(50))) and b["drop"] == pytest.approx(700)
    assert b["lock"] == "run"
    b = by_name(c.patch(url, json={"run": 800}).json())["Br1"]["brace"]         # typing the locked one keeps the angle
    assert b["run"] == pytest.approx(800) and b["drop"] / b["run"] == pytest.approx(700 / (600 / math.tan(math.radians(50))))


def test_impossible_brace_refused_and_nothing_saved(api):
    path, c = api
    br = by_name(brace(c))["Br1"]
    before = path.read_text()
    assert c.patch(f"/api/edges/{br['id']}/brace", json={"run": 4000}).status_code == 422  # off the end of B1
    assert c.patch(f"/api/edges/{br['id']}/brace", json={"angle": 95}).status_code == 422
    assert path.read_text() == before
    p1 = by_name(c.get("/api/scene").json())["P1"]
    assert c.patch(f"/api/edges/{p1['id']}/brace", json={"drop": 500}).status_code == 422  # not a set-out brace


def test_type_and_size_change(api):
    _, c = api
    br = by_name(brace(c))["Br1"]
    s = c.patch(f"/api/edges/{br['id']}", json={"depth": 175, "thickness": 125}).json()
    assert (by_name(s)["Br1"]["depth"], by_name(s)["Br1"]["thickness"]) == (175, 125)
    b1 = by_name(s)["B1"]
    assert c.patch(f"/api/edges/{b1['id']}", json={"type": "brace"}).status_code == 422  # a level timber is no brace


def test_two_timbers_in_a_line_both_get_their_overlay(api):
    _, c = api
    b1_end = by_name(c.get("/api/scene").json())["B1"]["b"]
    s = post(c, {"node": b1_end}, {"point": [6000, 0, 2500]}).json()
    assert s["export_error"] is None and by_name(s)["B3"]["overlay"] and by_name(s)["B1"]["overlay"]


def test_posts_stay_plumb_and_beams_stay_level_when_a_node_moves(api):
    _, c = api
    s = c.get("/api/scene").json()
    s = c.patch(f"/api/nodes/{by_name(s)['P1']['a']}", json={"point": [0, 0, -300]}).json()  # a longer post: still fine
    assert not any(m["failures"] for m in s["members"])
    corner = node(s, "N1")["id"]
    m = by_name(c.patch(f"/api/nodes/{corner}", json={"point": [0, 0, 3500]}).json())  # the plates rise with the corner
    assert m["B1"]["start"] == [0, 0, 3500] and m["B1"]["end"] == [3000, 0, 3500] and m["B2"]["end"] == [0, 3000, 3500]
    assert m["P1"]["start"] == [0, 0, -300] and not any(x["failures"] for x in m.values())
    m = by_name(c.patch(f"/api/nodes/{m['P1']['a']}", json={"point": [400, 0, -300]}).json())  # the foot takes the corner
    assert m["P1"]["end"] == [400, 0, 3500] and m["B1"]["start"] == [400, 0, 3500]


def test_a_sloping_timber_cannot_be_made_a_post_or_beam(api):
    path, c = api
    br = by_name(brace(c))["Br1"]
    before = path.read_text()
    for t in ("post", "beam"):
        r = c.patch(f"/api/edges/{br['id']}", json={"type": t})
        assert r.status_code == 422 and ("plumb" in r.json()["detail"] or "level" in r.json()["detail"])
    assert c.post("/api/edges", json={"a": {"point": [0, 0, 0]}, "b": {"point": [5, 0, 2400]}, "type": "post"}).status_code == 422
    assert path.read_text() == before


def test_cut_length_runs_from_joint_end_to_joint_end(scene):
    members, s = scene
    for name, m in by_name(s).items():
        assert m["cut_length"] == pytest.approx(members[name].blank_length)
    assert by_name(s)["P1"]["cut_length"] > by_name(s)["P1"]["length"] - 1  # the tenon reaches past the c-c length


def test_section_change_keeps_the_joint(api):
    _, c = api
    b2 = by_name(c.get("/api/scene").json())["B2"]
    s = c.patch(f"/api/edges/{b2['id']}", json={"thickness": 250}).json()
    assert by_name(s)["B2"]["thickness"] == 250 and not by_name(s)["B2"]["failures"]
    # a deeper B2 on the same axis would hang below B1's bed: the joint refuses that (phase 1 raised the axis)
    assert by_name(c.patch(f"/api/edges/{b2['id']}", json={"depth": 300}).json())["B2"]["failures"]
    assert s["export_error"] is None


def test_deleting_a_timber_frees_the_nodes_on_it_and_drops_its_joint(api):
    path, c = api
    s = brace(c)
    p1, br = by_name(s)["P1"], by_name(s)["Br1"]
    r = c.delete(f"/api/edges/{p1['id']}")                     # a brace can't lose a side of its triangle
    assert r.status_code == 422 and "Br1" in r.json()["detail"]
    c.delete(f"/api/edges/{br['id']}")
    b1 = by_name(c.get("/api/scene").json())["B1"]
    s = post(c, {"on": b1["id"], "point": [1500, 0, 2500]}, {"point": [1500, 0, 0]}).json()  # a post under B1
    head = by_name(s)["P2"]["a"]
    at = node(s, next(n["name"] for n in s["nodes"] if n["id"] == head))["point"]
    s = c.delete(f"/api/edges/{b1['id']}").json()
    assert [m["name"] for m in s["members"]] == ["P1", "B2", "P2"]
    assert next(n for n in s["nodes"] if n["id"] == head)["point"] == at  # the post's head stays put
    assert Document.from_json(path.read_text()).joints == []
    c.delete(f"/api/edges/{p1['id']}")
    s = post(c, {"point": [0, 0, 0]}, {"point": [0, 0, 2400]}).json()
    assert by_name(s)["P1"]["id"] != p1["id"]  # ids are never reused


@pytest.mark.parametrize("body", [
    {"a": {"point": [0, 0, 0]}, "b": {"point": [0, 0, 10]}},              # too short
    {"a": {"point": [0, 0, 0]}, "b": {"point": [0, 0, 2400]}, "depth": 0},  # no section
    {"a": {"point": [0, 0, 0]}, "b": {"point": [0, 0, 1e9]}},             # off the site
    {"a": {"point": [0, 0]}, "b": {"point": [0, 0, 2400]}},               # not a point
    {"a": {}, "b": {"point": [0, 0, 2400]}},                              # neither node nor point
    {"a": {"point": [0, 0, 0]}, "b": {"point": [0, 0, 2400]}, "type": "purlin"},     # no such type
    {"a": {"point": [0, 0, 0]}, "b": {"point": [0, 0, 2400]}, "type": "rafter"},     # a plumb rafter
])
def test_bad_timbers_refused(api, body):
    path, c = api
    before = path.read_text()
    assert c.post("/api/edges", json=body).status_code == 422
    assert path.read_text() == before


def test_unknown_ids_and_bad_moves_refused(api):
    path, c = api
    assert c.delete("/api/edges/nope").status_code == 404
    assert c.patch("/api/nodes/nope", json={"point": [0, 0, 0]}).status_code == 404
    s = c.get("/api/scene").json()
    before = path.read_text()
    b1 = by_name(s)["B1"]
    assert c.patch(f"/api/nodes/{b1['b']}", json={"point": [10, 0, 2500]}).status_code == 422  # B1 10 mm long
    assert path.read_text() == before


def test_document_round_trip_and_unknown_schema():
    doc = document()
    assert Document.from_json(doc.to_json()) == doc
    with pytest.raises(ValueError):
        Document.from_json(doc.to_json().replace('"schema": 2', '"schema": 99'))


def test_phase_4_saves_are_migrated():
    """A schema 1 frame (free timbers) opens as a wireframe: ends that meet share a node; the export is unchanged."""
    v1 = {"schema": 1, "next_id": 4, "frames": [], "joints": [
        {"kind": "CornerTenonThroughLap", "members": ["m1", "m2", "m3"], "params": {"top_plate": "b"}}], "members": [
        {"id": "m1", "name": "P1", "start": [0, 0, 0], "end": [0, 0, 2400], "width": 200, "height": 200},
        {"id": "m2", "name": "B1", "start": [0, 0, 2500], "end": [3000, 0, 2500], "width": 200, "height": 200},
        {"id": "m3", "name": "B2", "start": [0, 0, 2500], "end": [0, 3000, 2500], "width": 200, "height": 200}]}
    import json
    doc = Document.from_json(json.dumps(v1))
    assert [e.type for e in doc.edges] == ["post", "beam", "beam"]
    assert doc.edges[1].a == doc.edges[2].a  # the plates share their corner node
    model, _, failures = build_model(doc)
    assert not failures and canonicalise(write_btlx(model)) == GOLDEN.read_text()


@pytest.mark.parametrize("name,end,to", [
    ("B2", "b", [3000, 0, 2500]),          # B2 on top of B1
    ("P1", "a", [-500, 0, -100]),          # the corner pulled out of square by the post's foot
    ("B1", "b", [2121, 2121, 2500]),       # plates not square in plan
])
def test_an_edit_that_breaks_the_joint_never_locks_the_frame(api, name, end, to):
    """Phase 4 review finding 1: these used to raise out of process_joinery after the edit was saved, so the frame
    could never be opened again. Now the joint's members go red and the frame still opens, also after a restart."""
    path, c = api
    m = by_name(c.get("/api/scene").json())[name]
    r = c.patch(f"/api/nodes/{m[end]}", json={"point": to})
    assert r.status_code == 200
    assert by_name(r.json())[name]["failures"]
    assert TestClient(create_app(Store(str(path), document))).get("/api/scene").status_code == 200


def test_two_timbers_on_top_of_each_other_cost_only_their_own_overlay(api):
    _, c = api
    c.post("/api/edges", json={"a": {"point": [3000, 0, 0]}, "b": {"point": [3000, 0, 2400]}})
    s = c.get("/api/scene").json()
    p2 = by_name(s)["P2"]
    s = c.post("/api/edges", json={"a": {"node": p2["a"]}, "b": {"node": p2["b"]}}).json()
    assert s["export_error"] is None
    assert by_name(s)["B1"]["overlay"] and by_name(s)["P1"]["overlay"]
    assert by_name(s)["P2"]["overlay"] is None and by_name(s)["P3"]["overlay"] is None


def test_an_edit_that_cannot_be_saved_changes_nothing(api, monkeypatch):
    path, c = api
    before = c.get("/api/scene").json()
    monkeypatch.setattr(Document, "save", lambda self, p: (_ for _ in ()).throw(OSError("disk full")))
    with pytest.raises(OSError):
        c.post("/api/edges", json={"a": {"point": [3000, 0, 0]}, "b": {"point": [3000, 0, 2400]}})
    monkeypatch.undo()
    assert c.get("/api/scene").json() == before


def test_typed_length_moves_the_end_fewer_timbers_meet_at(api):
    _, c = api
    s = brace(c)
    p1, b1 = by_name(s)["P1"], by_name(s)["B1"]
    s = c.patch(f"/api/edges/{p1['id']}", json={"length": 2700}).json()   # the foot goes down; the plates stay put
    m = by_name(s)
    assert m["P1"]["start"] == pytest.approx([0, 0, -200]) and m["P1"]["length"] == pytest.approx(2700)
    assert m["B1"]["start"] == pytest.approx([0, 0, 2500]) and m["B1"]["end"] == pytest.approx([3000, 0, 2500])
    assert m["Br1"]["brace"]["drop"] == pytest.approx(600)                 # measured from the corner, not the foot
    m = by_name(c.patch(f"/api/edges/{b1['id']}", json={"length": 3500}).json())   # the open end goes out
    assert m["B1"]["start"] == pytest.approx([0, 0, 2500]) and m["B1"]["end"] == pytest.approx([3500, 0, 2500])
    assert not m["B1"]["failures"]


def test_length_refused_where_it_cannot_be_typed(api):
    path, c = api
    s = brace(c)
    before = path.read_text()
    br, b1 = by_name(s)["Br1"], by_name(s)["B1"]
    assert c.patch(f"/api/edges/{br['id']}", json={"length": 1000}).status_code == 422   # drop, run, angle set it
    assert c.patch(f"/api/edges/{b1['id']}", json={"length": 500}).status_code == 422    # the brace foot would fall off B1
    assert c.patch(f"/api/edges/{b1['id']}", json={"length": 0}).status_code == 422
    assert path.read_text() == before


@pytest.mark.parametrize("a,b,kind", [
    ({"point": [1000, 0, 0]}, {"point": [2000, 0, 1500]}, "rafter"),                    # sloping, not a corner triangle
    ({"on": "P1", "point": [0, 0, 1900]}, {"point": [600, 0, 2800]}, "rafter"),          # one end on a timber only
    ({"on": "P1", "point": [0, 0, 1900]}, {"on": "B1", "point": [600, 0, 2500]}, "brace"),  # closes the triangle
])
def test_a_sloping_timber_is_a_brace_only_if_it_closes_a_corner_triangle(api, a, b, kind):
    _, c = api
    ids = {m["name"]: m["id"] for m in c.get("/api/scene").json()["members"]}
    for end in (a, b):
        if "on" in end:
            end["on"] = ids[end["on"]]
    s = c.post("/api/edges", json={"a": a, "b": b}).json()
    new = next(m for m in s["members"] if m["id"] not in ids.values())
    assert new["type"] == kind and new["straight"] and not new["failures"]
    assert (new["brace"] is not None) == (kind == "brace") and (new["pitch"] is not None) == (kind == "rafter")
    if kind == "rafter":
        assert new["name"] == "R1" and (new["depth"], new["thickness"]) == (150, 75)
    assert c.post("/api/edges", json={"a": {"point": [4000, 0, 0]}, "b": {"point": [5000, 0, 1000]},
                                      "type": "brace"}).status_code == 422          # a brace needs its triangle


def test_rafter_pitch_run_and_rise_with_one_padlock(api):
    path, c = api
    s = c.post("/api/edges", json={"a": {"point": [3000, 0, 2500]}, "b": {"point": [4500, 0, 3500]}}).json()
    r = by_name(s)["R1"]
    assert r["pitch"]["run"] == pytest.approx(1500) and r["pitch"]["rise"] == pytest.approx(1000)
    assert r["pitch"]["pitch"] == pytest.approx(33.69, abs=0.01) and r["pitch"]["lock"] == "run"
    url = f"/api/edges/{r['id']}/pitch"
    p = by_name(c.patch(url, json={"pitch": 45}).json())["R1"]                 # run locked: the rise follows
    assert p["pitch"]["run"] == pytest.approx(1500) and p["pitch"]["rise"] == pytest.approx(1500)
    # the end fewer timbers meet at moves: both have one, so the second; the first stays on the plate
    assert p["start"] == pytest.approx([3000, 0, 2500]) and p["end"] == pytest.approx([4500, 0, 4000])
    c.patch(url, json={"lock": "rise"})
    p = by_name(c.patch(url, json={"pitch": 60}).json())["R1"]                 # rise locked: the run follows
    assert p["pitch"]["rise"] == pytest.approx(1500) and p["pitch"]["run"] == pytest.approx(1500 / 3 ** 0.5)
    p = by_name(c.patch(url, json={"run": 1000}).json())["R1"]                 # rise locked, run typed: pitch follows
    assert p["pitch"]["pitch"] == pytest.approx(56.31, abs=0.01)
    before = path.read_text()
    assert c.patch(url, json={"pitch": 90}).status_code == 422
    assert c.patch(url, json={"pitch": 30, "run": 900}).status_code == 422     # one value at a time
    assert path.read_text() == before


def test_old_sloping_timbers_beyond_the_straighten_limit_open_as_rafters(tmp_path):
    import json
    path = tmp_path / "frame.json"   # 10 degrees off plumb on a 2.5 m stick: past 5 degrees, so meant
    path.write_text(json.dumps({"schema": 1, "next_id": 2, "frames": [], "joints": [], "members": [
        {"id": "m1", "name": "P1", "start": [441, 0, 0], "end": [0, 0, 2500], "width": 200, "height": 200}]}))
    m = TestClient(create_app(Store(str(path), document))).get("/api/scene").json()["members"][0]
    assert m["type"] == "rafter" and m["name"] == "R1" and m["straight"] and not m["failures"]


def test_phase_4_braces_are_migrated_onto_their_corner():
    """A schema 1 brace whose ends lie on the post's and plate's centrelines opens as a set-out brace."""
    import json
    v1 = {"schema": 1, "next_id": 5, "frames": [], "joints": [], "members": [
        {"id": "m1", "name": "P1", "start": [0, 0, 0], "end": [0, 0, 2500], "width": 200, "height": 200},
        {"id": "m2", "name": "B1", "start": [0, 0, 2500], "end": [3000, 0, 2500], "width": 200, "height": 200},
        {"id": "m4", "name": "Br1", "start": [0, 0, 1900], "end": [600, 0, 2500], "width": 100, "height": 150}]}
    doc = Document.from_json(json.dumps(v1))
    b = doc.brace("m4")
    assert b and b["drop"] == pytest.approx(600) and b["run"] == pytest.approx(600)
    doc.validate()


def leaning(tmp_path):
    """A phase 4 frame with P1 drawn 40 mm off plumb: it opens, red, and stays editable."""
    import json
    path = tmp_path / "frame.json"
    path.write_text(json.dumps({"schema": 1, "next_id": 4, "frames": [], "joints": [], "members": [
        {"id": "m1", "name": "P1", "start": [40, 0, 0], "end": [0, 0, 2500], "width": 200, "height": 200},
        {"id": "m2", "name": "B1", "start": [0, 0, 2500], "end": [3000, 0, 2500], "width": 200, "height": 200},
        {"id": "m3", "name": "B2", "start": [0, 0, 2500], "end": [0, 3000, 2530], "width": 200, "height": 200}]}))
    return TestClient(create_app(Store(str(path), document)))


def test_a_timber_not_quite_straight_opens_red_and_can_be_straightened(tmp_path):
    c = leaning(tmp_path)
    m = by_name(c.get("/api/scene").json())
    assert m["P1"]["type"] == "post" and not m["P1"]["straight"] and m["P1"]["failures"]
    assert m["P1"]["straighten"] == ["vertical"] and m["B1"]["straighten"] == []
    assert m["B1"]["straight"]
    m = by_name(c.patch(f"/api/edges/{m['B1']['id']}", json={"depth": 250}).json())   # other edits still work
    r = c.post(f"/api/edges/{m['P1']['id']}/straighten", json={"axis": "vertical"})
    m = by_name(r.json())
    # the corner has three timbers, the foot one: the foot moves under the corner
    assert m["P1"]["straight"] and m["P1"]["start"] == [0, 0, 0] and m["P1"]["end"] == [0, 0, 2500]
    assert m["B1"]["start"] == [0, 0, 2500]


def test_straighten_horizontal_levels_a_beam_and_refuses_a_stub(tmp_path):
    c = leaning(tmp_path)
    m = by_name(c.get("/api/scene").json())
    assert not m["B2"]["straight"]
    m = by_name(c.post(f"/api/edges/{m['B2']['id']}/straighten", json={"axis": "horizontal"}).json())
    assert m["B2"]["straight"] and m["B2"]["start"] == [0, 0, 2500] and m["B2"]["end"] == [0, 3000, 2500]
    # laid down, P1's foot would come up beside the corner, 40 mm away: too short to be a timber
    assert c.post(f"/api/edges/{m['P1']['id']}/straighten", json={"axis": "horizontal"}).status_code == 422


def test_a_straight_timber_is_never_tilted_by_an_edit(api):
    path, c = api
    p1 = by_name(c.get("/api/scene").json())["P1"]
    before = path.read_text()
    assert c.post(f"/api/edges/{p1['id']}/straighten", json={"axis": "sideways"}).status_code == 422
    assert c.post(f"/api/edges/{p1['id']}/straighten", json={"axis": "vertical"}).status_code == 200  # already plumb
    assert path.read_text() == before


def test_max_lean_falls_from_20_degrees_when_short_to_5_at_2_m():
    from oakframe.persistence.document import max_lean
    assert [max_lean(x) for x in (100, 300, 1150, 2000, 6000)] == pytest.approx([20, 20, 12.5, 5, 5])



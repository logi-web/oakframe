import pytest
from compas_timber.errors import FeatureApplicationError
from compas_timber.fabrication import Mortise
from fastapi.testclient import TestClient
from fixtures.model_b.build import FRAMES, build

from oakframe.api.app import create_app
from oakframe.kernel.mesh import member_mesh


@pytest.fixture(scope="module")
def scene():
    _, members = build()
    return members, TestClient(create_app(members, FRAMES)).get("/api/scene").json()


def test_scene_has_every_member_and_frame(scene):
    _, s = scene
    assert [m["name"] for m in s["members"]] == ["P1", "B1", "B2"]
    assert [f["name"] for f in s["frames"]] == list(FRAMES)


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

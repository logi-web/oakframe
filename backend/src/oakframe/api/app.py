"""Thin HTTP layer: the viewport asks for the scene, nothing else yet."""
from types import SimpleNamespace

from fastapi import FastAPI

from oakframe.export.overlay import part_overlay
from oakframe.export.readback import read
from oakframe.facemap.matrix import match_part
from oakframe.kernel.build import write_btlx
from oakframe.kernel.mesh import member_mesh


def create_app(model, members, frames):
    """members: name -> beam of the model. frames: name -> {"origin", "xaxis", "yaxis"} of each wall/bent plane.
    shortcut: frames are plain dicts until the datum package (Frame2D) exists."""
    xml = write_btlx(model)  # before the meshes compute geometry (C31)
    lines = [SimpleNamespace(start=list(b.centerline.start), end=list(b.centerline.end)) for b in members.values()]
    names = list(members)
    overlays = {names[match_part(p, lines)]: part_overlay(p) for p in read(xml)}
    scene = {
        "members": [{"name": n, **member_mesh(b), "overlay": overlays[n]} for n, b in members.items()],
        "frames": [{"name": n, **f} for n, f in frames.items()],
    }
    app = FastAPI()

    @app.get("/api/scene")
    def get_scene():
        return scene

    return app

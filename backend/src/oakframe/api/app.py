"""Thin HTTP layer: the viewport asks for the scene, nothing else yet (phase 2)."""
from fastapi import FastAPI

from oakframe.kernel.mesh import member_mesh


def create_app(members, frames):
    """members: name -> beam. frames: name -> {"origin", "xaxis", "yaxis"} of each wall/bent plane.
    shortcut: frames are plain dicts until the datum package (Frame2D) exists."""
    scene = {
        "members": [{"name": n, **member_mesh(b)} for n, b in members.items()],
        "frames": [{"name": n, **f} for n, f in frames.items()],
    }
    app = FastAPI()

    @app.get("/api/scene")
    def get_scene():
        return scene

    return app

"""Thin HTTP layer over the frame document. Every edit is validated here (trust boundary), saved at once, and
answered with the rebuilt scene, so the viewport never holds state the server doesn't."""
import copy
import os
import threading
from dataclasses import asdict
from types import SimpleNamespace
from typing import Annotated, Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field, model_validator

from oakframe.export.overlay import part_overlay
from oakframe.export.readback import read
from oakframe.facemap.matrix import match_part
from oakframe.kernel.build import write_btlx
from oakframe.kernel.mesh import member_mesh
from oakframe.kernel.model import build_model
from oakframe.persistence.document import Document

Coord = Annotated[float, Field(allow_inf_nan=False, ge=-100_000, le=100_000)]  # mm: a 200 m site is plenty
Size = Annotated[float, Field(allow_inf_nan=False, ge=20, le=1000)]
MIN_LENGTH = 50.0  # mm: shorter than any real timber, longer than a double click


def _length(a, b):
    return sum((q - p) ** 2 for p, q in zip(a, b)) ** 0.5


class MemberIn(BaseModel):
    start: tuple[Coord, Coord, Coord]
    end: tuple[Coord, Coord, Coord]
    width: Size
    height: Size

    @model_validator(mode="after")
    def _long_enough(self):
        if _length(self.start, self.end) < MIN_LENGTH:
            raise ValueError(f"a timber must be at least {MIN_LENGTH:.0f} mm long")
        return self


class MemberPatch(BaseModel):
    start: Optional[tuple[Coord, Coord, Coord]] = None
    end: Optional[tuple[Coord, Coord, Coord]] = None
    width: Optional[Size] = None
    height: Optional[Size] = None


def scene(doc):
    model, beams, failures = build_model(doc)
    overlays, export_error = {}, None
    try:
        xml = write_btlx(model)  # before the meshes compute geometry (C31)
        ids = list(beams)
        lines = [SimpleNamespace(start=list(b.centerline.start), end=list(b.centerline.end)) for b in beams.values()]
        for p in read(xml):
            try:
                overlays[ids[match_part(p, lines)]] = part_overlay(p)
            except AssertionError:  # e.g. two timbers drawn on top of each other: only they lose the overlay
                pass
    except RuntimeError as e:  # the drawing still shows; the overlay and export say why not
        export_error = str(e)
    members = []
    for m in doc.members:
        mesh = member_mesh(beams[m.id])
        mesh["failures"] = failures.get(m.id, []) + mesh["failures"]
        members.append({"id": m.id, "name": m.name, "start": m.start, "end": m.end, "width": m.width,
                        "height": m.height, **mesh, "overlay": overlays.get(m.id)})
    return {"members": members, "frames": [asdict(f) for f in doc.frames], "export_error": export_error}


class Store:
    """The open document and where it is saved. One lock: edits and rebuilds never interleave."""

    def __init__(self, path, seed):
        self.path, self.lock = path, threading.Lock()
        if os.path.exists(path):
            with open(path) as f:
                self.doc = Document.from_json(f.read())
        else:
            self.doc = seed()
            self.doc.save(path)
        self._scene = None

    def scene(self):
        if self._scene is None:
            self._scene = scene(self.doc)
        return self._scene

    def edit(self, change):
        """Change a copy, build its scene, save it, and only then make it the document: an edit that can't be
        built or saved leaves memory and disk as they were."""
        with self.lock:
            doc = copy.deepcopy(self.doc)
            try:
                change(doc)
            except KeyError as e:
                raise HTTPException(404, f"no member {e.args[0]}")
            try:
                built = scene(doc)
            except Exception as e:  # never save a document that can't be shown: it would lock the carpenter out
                raise HTTPException(422, f"that change can't be built: {e}")
            doc.save(self.path)
            self.doc, self._scene = doc, built
            return built


def create_app(store):
    app = FastAPI()

    @app.get("/api/scene")
    def get_scene():
        with store.lock:
            return store.scene()

    @app.post("/api/members")
    def add_member(m: MemberIn):
        return store.edit(lambda d: d.add_member(m.start, m.end, m.width, m.height))

    @app.patch("/api/members/{member_id}")
    def change_member(member_id: str, p: MemberPatch):
        changes = p.model_dump(exclude_none=True)

        def change(d):
            old = d.member(member_id)
            if _length(changes.get("start", old.start), changes.get("end", old.end)) < MIN_LENGTH:
                raise HTTPException(422, f"a timber must be at least {MIN_LENGTH:.0f} mm long")
            d.change_member(member_id, **changes)
        return store.edit(change)

    @app.delete("/api/members/{member_id}")
    def delete_member(member_id: str):
        return store.edit(lambda d: d.delete_member(member_id))

    return app

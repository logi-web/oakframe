"""Thin HTTP layer over the frame document. Every edit is validated here (trust boundary), saved at once, and
answered with the rebuilt scene, so the viewport never holds state the server doesn't."""
import copy
import os
import threading
from dataclasses import asdict
from types import SimpleNamespace
from typing import Annotated, Literal, Optional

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
Point = tuple[Coord, Coord, Coord]


class End(BaseModel):
    """One end of a new timber: an existing node, a point on an existing timber, or a free point."""
    node: Optional[str] = None
    on: Optional[str] = None
    point: Optional[Point] = None

    @model_validator(mode="after")
    def _one_kind(self):
        if (self.node is None) == (self.point is None):
            raise ValueError("an end is a node or a point")
        if self.on is not None and self.point is None:
            raise ValueError("a point on a timber needs the point")
        return self


class EdgeIn(BaseModel):
    a: End
    b: End
    type: Optional[Literal["post", "beam", "brace", "rafter"]] = None
    depth: Optional[Size] = None
    thickness: Optional[Size] = None


class EdgePatch(BaseModel):
    type: Optional[Literal["post", "beam", "brace", "rafter"]] = None
    depth: Optional[Size] = None
    thickness: Optional[Size] = None
    length: Optional[Annotated[float, Field(allow_inf_nan=False, gt=0, le=20_000)]] = None


class StraightenIn(BaseModel):
    axis: Literal["vertical", "horizontal"]


class BracePatch(BaseModel):
    drop: Optional[Annotated[float, Field(allow_inf_nan=False, gt=0, le=20_000)]] = None
    run: Optional[Annotated[float, Field(allow_inf_nan=False, gt=0, le=20_000)]] = None
    angle: Optional[Annotated[float, Field(allow_inf_nan=False, gt=0, lt=180)]] = None
    lock: Optional[Literal["drop", "run", "angle"]] = None


class PitchPatch(BaseModel):
    pitch: Optional[Annotated[float, Field(allow_inf_nan=False, gt=0, lt=90)]] = None
    run: Optional[Annotated[float, Field(allow_inf_nan=False, gt=0, le=20_000)]] = None
    rise: Optional[Annotated[float, Field(allow_inf_nan=False, gt=0, le=20_000)]] = None
    lock: Optional[Literal["pitch", "run", "rise"]] = None


class NodePatch(BaseModel):
    point: Point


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
    for e, m in zip(doc.edges, doc.timbers()):
        mesh = member_mesh(beams[m.id])
        straight = doc.straight(m.id)
        options = doc.straighten_options(m.id)
        bent = ["not quite plumb or level: straighten it"] if options else []  # further out than max_lean is deliberate
        mesh["failures"] = bent + failures.get(m.id, []) + mesh["failures"]
        members.append({"id": e.id, "name": e.name, "type": e.type, "a": e.a, "b": e.b, "start": m.start, "end": m.end,
                        "depth": e.depth, "thickness": e.thickness,
                        "length": sum((q - p) ** 2 for p, q in zip(m.start, m.end)) ** 0.5,
                        "cut_length": beams[m.id].blank_length,  # end of joint to end of joint: BTLx Part Length
                        "straight": straight, "straighten": options,
                        "brace": doc.brace(e.id), "pitch": doc.pitch(e.id), **mesh, "overlay": overlays.get(m.id)})
    nodes = [{"id": n.id, "name": n.name, "point": doc.position(n.id), "on": n.on, "origin": n.origin} for n in doc.nodes]
    return {"members": members, "nodes": nodes, "frames": [asdict(f) for f in doc.frames], "export_error": export_error}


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
                doc.validate(self.doc)
            except KeyError as e:
                raise HTTPException(404, f"no node or timber {e.args[0]}")
            except ValueError as e:
                raise HTTPException(422, str(e))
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

    @app.post("/api/edges")
    def add_edge(e: EdgeIn):
        return store.edit(lambda d: d.add_edge(e.a.model_dump(exclude_none=True), e.b.model_dump(exclude_none=True),
                                               e.type, e.depth, e.thickness))

    @app.patch("/api/edges/{edge_id}")
    def change_edge(edge_id: str, p: EdgePatch):
        return store.edit(lambda d: d.change_edge(edge_id, **p.model_dump(exclude_none=True)))

    @app.post("/api/edges/{edge_id}/straighten")
    def straighten(edge_id: str, p: StraightenIn):
        return store.edit(lambda d: d.straighten(edge_id, p.axis))

    @app.patch("/api/edges/{edge_id}/pitch")
    def set_pitch(edge_id: str, p: PitchPatch):
        return store.edit(lambda d: d.set_pitch(edge_id, **p.model_dump(exclude_none=True)))

    @app.patch("/api/edges/{edge_id}/brace")
    def set_brace(edge_id: str, p: BracePatch):
        return store.edit(lambda d: d.set_brace(edge_id, **p.model_dump(exclude_none=True)))

    @app.delete("/api/edges/{edge_id}")
    def delete_edge(edge_id: str):
        return store.edit(lambda d: d.delete_edge(edge_id))

    @app.patch("/api/nodes/{node_id}")
    def move_node(node_id: str, p: NodePatch):
        return store.edit(lambda d: d.move_node(node_id, p.point))

    return app

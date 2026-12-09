"""The wireframe (nodes and typed edges) and the timbers resolved from it. Pure data, no compas."""
from dataclasses import dataclass
from typing import Optional

TYPES = ("post", "beam", "brace", "rafter")
PREFIX = {"post": "P", "beam": "B", "brace": "Br", "rafter": "R"}  # B1/B2 stay the Model B plates (GLOSSARY)
DEFAULT_SIZE = {"post": (200.0, 200.0), "beam": (200.0, 200.0), "brace": (150.0, 100.0), "rafter": (150.0, 75.0)}  # depth x thickness


@dataclass(frozen=True)
class Node:
    """A free point, or a point on a timber held as a distance along it from one of its end nodes,
    so it goes with that timber (a brace foot stays the same distance down the post from the corner)."""
    id: str
    name: str
    point: Optional[tuple] = None  # world mm, for a free node
    on: Optional[str] = None       # edge id, for a node on a timber
    origin: Optional[str] = None   # the end node of `on` the distance runs from
    distance: float = 0.0


@dataclass(frozen=True)
class Edge:
    """One timber between two nodes: its centreline."""
    id: str  # stable, never reused: joints refer to it
    name: str
    a: str
    b: str
    type: str
    depth: float      # in the wall plane (compas height, C81)
    thickness: float  # across it (compas width)
    lock: str = "drop"  # which set-out value stays put when another is typed: brace drop/run/angle, rafter pitch/run/rise


@dataclass(frozen=True)
class Member:
    """A resolved timber, what the kernel builds a Beam from."""
    id: str
    name: str
    start: tuple
    end: tuple
    width: float
    height: float


@dataclass(frozen=True)
class JointRef:
    kind: str       # a joint class the kernel knows, e.g. "CornerTenonThroughLap"
    members: tuple  # edge ids, in the joint's argument order
    params: dict

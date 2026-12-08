"""A drawn timber. Pure data, no compas: the kernel turns it into a compas Beam."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Member:
    id: str      # stable, never reused: joints refer to it
    name: str    # what the carpenter reads: P1, B1, ...
    start: tuple  # centreline ends, world mm
    end: tuple
    width: float  # section; compas lays it out from the centreline direction (C81)
    height: float


@dataclass(frozen=True)
class JointRef:
    kind: str       # a joint class the kernel knows, e.g. "CornerTenonThroughLap"
    members: tuple  # member ids, in the joint's argument order
    params: dict

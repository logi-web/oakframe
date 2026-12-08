"""Phase 0.5 face-mapping matrix: the specification.

Every expected word below is written from carpentry, before any compas output was seen.
Do not change an expected word to make a run pass (same spirit as C0). A row changes only
when a human decides the carpentry was wrong, and the commit says why.

Geometry is in mm, world Z up. Wall X runs along +X, wall Y along +Y, the building is on
the +Y side of wall X. Members are drawn the way a carpenter might click them: start -> end,
section from compas defaults (no z_vector), because that is what a drawing tool would produce.
"""
from dataclasses import dataclass
from itertools import product

INVARIANT = "INVARIANT"  # carpentry does not care which face, but it must be the same word in every case of the group


@dataclass(frozen=True)
class Member:
    name: str
    start: tuple
    end: tuple
    width: float
    height: float
    words: dict  # world unit direction -> carpenter word, for faces and ends


@dataclass(frozen=True)
class Expect:
    member: str
    processing: str
    face: object  # carpenter word, a tuple of acceptable words, or INVARIANT
    at: str  # which end of the member the processing sits nearer to


@dataclass(frozen=True)
class Case:
    name: str
    group: str  # INVARIANT faces must agree across a group
    joint: str  # compas joint class name; arguments are members in order
    members: tuple
    expect: tuple


def _rev(a, b, flip):
    return (b, a) if flip else (a, b)


H = 2400.0  # post height
PZ = H + 100.0  # plate axis: 200 deep plates sit on the post head
L = 3000.0  # plate length


def _corner(hand, post_down, b1_rev, b2_rev):
    cx, s = (0.0, 1.0) if hand == "near" else (L, -1.0)  # s = +1 when wall Y's outside is -X
    p1 = Member("P1", *_rev((cx, 0, 0), (cx, 0, H), post_down), 200, 200, {
        (0, -1, 0): "outside of wall X", (0, 1, 0): "inside of wall X",
        (-s, 0, 0): "outside of wall Y", (s, 0, 0): "inside of wall Y",
        (0, 0, -1): "foot", (0, 0, 1): "head"})
    b1 = Member("B1", *_rev((cx, 0, PZ), (cx + s * L, 0, PZ), b1_rev), 200, 200, {
        (0, 0, 1): "top", (0, 0, -1): "bed", (0, -1, 0): "outside", (0, 1, 0): "inside",
        (-s, 0, 0): "corner end", (s, 0, 0): "far end"})
    b2 = Member("B2", *_rev((cx, 0, PZ), (cx, L, PZ), b2_rev), 200, 200, {
        (0, 0, 1): "top", (0, 0, -1): "bed", (-s, 0, 0): "outside", (s, 0, 0): "inside",
        (0, -1, 0): "corner end", (0, 1, 0): "far end"})
    tag = f"{hand} corner, post {'down' if post_down else 'up'}, B1 {'to' if b1_rev else 'from'} corner, B2 {'to' if b2_rev else 'from'} corner"
    return [
        # B1 is the lower plate (GLOSSARY: the post goes through B1's half first): lapped from the top.
        Case(f"lap | {tag}", "corner lap", "LLapJoint", (b1, b2), (
            Expect("B1", "Lap", "top", "corner end"),
            Expect("B2", "Lap", "bed", "corner end"),
            # Added 2026-12-08 by the user: stock arrives rough sawn, so each plate end is cut square,
            # flush with the outside of the other wall. Which face references a square cut doesn't matter.
            Expect("B1", "JackRafterCut", INVARIANT, "corner end"),
            Expect("B2", "JackRafterCut", INVARIANT, "corner end"))),
        # A tenon's long side runs along the member it enters. Spec p.50: Length runs across the
        # reference side, so the reference face must be one whose normal is across that member.
        Case(f"P1-B1 | {tag}", "corner P1-B1", "LTenonMortiseJoint", (p1, b1), (
            Expect("P1", "Tenon", ("inside of wall Y", "outside of wall Y"), "head"),
            Expect("B1", "Mortise", "bed", "corner end"))),
        Case(f"P1-B2 | {tag}", "corner P1-B2", "LTenonMortiseJoint", (p1, b2), (
            Expect("P1", "Tenon", ("inside of wall X", "outside of wall X"), "head"),
            Expect("B2", "Mortise", "bed", "corner end"))),
    ]


R2 = 2 ** -0.5


def _brace(hand, post_down, brace_rev):
    s = 1.0 if hand == "right" else -1.0  # right = brace on +X, seen from outside (-Y)
    post = Member("post", *_rev((0, 0, 0), (0, 0, 3000.0), post_down), 200, 200, {
        (0, -1, 0): "outside", (0, 1, 0): "inside", (1, 0, 0): "right", (-1, 0, 0): "left",
        (0, 0, -1): "foot", (0, 0, 1): "head"})
    brace = Member("brace", *_rev((s * 900.0, 0, 1500.0), (0, 0, 2400.0), brace_rev), 100, 150, {
        (0, -1, 0): "outside", (0, 1, 0): "inside",
        (s * R2, 0, R2): "upper edge", (-s * R2, 0, -R2): "lower edge",
        (-s * R2, 0, R2): "head", (s * R2, 0, -R2): "foot"})
    tag = f"{hand} hand, post {'down' if post_down else 'up'}, brace drawn {'head-foot' if brace_rev else 'foot-head'}"
    return [Case(f"brace | {tag}", "brace", "TTenonMortiseJoint", (brace, post), (
        Expect("brace", "Tenon", ("upper edge", "lower edge"), "head"),  # long side in the frame plane
        Expect("post", "Mortise", hand, "head")))]  # the post face the brace arrives on


CASES = [c for args in product(("near", "far"), (False, True), (False, True), (False, True)) for c in _corner(*args)]
CASES += [c for args in product(("right", "left"), (False, True), (False, True)) for c in _brace(*args)]

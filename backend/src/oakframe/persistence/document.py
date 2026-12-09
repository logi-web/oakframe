"""The frame document: a wireframe of nodes and typed edges, plus joints and wall frames. It is the source of
truth; timbers and the compas model are derived from it on every change. Our own JSON with a schema
version (C20, C82). Operations raise ValueError for an edit that can't stand (the API answers 422) and
KeyError for an unknown id (404)."""
import json
import math
import os
import tempfile
from dataclasses import asdict, dataclass, field, replace

from oakframe.datum.frame2d import Frame2D
from oakframe.members.member import DEFAULT_SIZE, PREFIX, TYPES, Edge, JointRef, Member, Node

SCHEMA = 2
MIN_LENGTH = 50.0  # mm: shorter than any real timber, longer than a double click
END_GAP = 1.0      # mm: a node on a timber must sit at least this far from its ends
MERGE = 0.5        # mm: a drawn point this close to a node is that node
LOCK = 0.01        # mm: how far a post may be off plumb, or a beam off level, end to end
BRACE_RULE = "a brace slopes and closes a triangle: start and end it on two timbers that meet at a corner"


def max_lean(length):
    """Degrees a timber may be off plumb or level and still be straightened: 20 up to 300 mm long, falling evenly to
    5 at 2 m, then 5. A short stick can be well out by eye; a long one only a little."""
    return 20 - 15 * min(1.0, max(0.0, (length - 300) / 1700))


def _sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _len(v):
    return math.sqrt(_dot(v, v))


def _unit(v):
    n = _len(v)
    return tuple(x / n for x in v)


def _along(o, d, t):
    return tuple(a + b * t for a, b in zip(o, d))


@dataclass
class Document:
    frames: list = field(default_factory=list)
    nodes: list = field(default_factory=list)
    edges: list = field(default_factory=list)
    joints: list = field(default_factory=list)
    next_id: int = 1

    # ---- lookup and geometry -------------------------------------------------------------------------
    def node(self, nid):
        for n in self.nodes:
            if n.id == nid:
                return n
        raise KeyError(nid)

    def edge(self, eid):
        for e in self.edges:
            if e.id == eid:
                return e
        raise KeyError(eid)

    def position(self, nid, _seen=()):
        n = self.node(nid)
        if n.point is not None:
            return n.point
        if nid in _seen:
            raise ValueError("these nodes are placed on each other in a loop")
        e = self.edge(n.on)
        o = self.position(n.origin, _seen + (nid,))
        other = self.position(e.b if n.origin == e.a else e.a, _seen + (nid,))
        return _along(o, _unit(_sub(other, o)), n.distance)

    def timbers(self):
        return [Member(e.id, e.name, self.position(e.a), self.position(e.b), e.thickness, e.depth) for e in self.edges]

    def straight(self, eid):
        """A post plumb or a beam level, end to end, within LOCK. A brace slopes by design, so it always is."""
        e = self.edge(eid)
        d = _sub(self.position(e.b), self.position(e.a))
        return {"post": math.hypot(d[0], d[1]), "beam": abs(d[2])}.get(e.type, 0.0) <= LOCK

    def validate(self, before=None):
        """Every timber long enough; every node on a timber strictly inside it; no post or beam that was straight
        (or new) is left leaning. One that was already off, from an old file, may stay off until it is straightened."""
        bent = {e.id for e in before.edges if not before.straight(e.id)} if before else set()
        for e in self.edges:
            d = _sub(self.position(e.b), self.position(e.a))
            if e.a == e.b or _len(d) < MIN_LENGTH:
                raise ValueError(f"{e.name} would be shorter than {MIN_LENGTH:.0f} mm")
            if not self.straight(e.id) and e.id not in bent:
                raise ValueError(f"{e.name} is a {e.type} and {e.type}s stay {'plumb' if e.type == 'post' else 'level'}")
        for n in self.nodes:
            if n.on is not None:
                e = self.edge(n.on)
                if n.origin not in (e.a, e.b):
                    raise ValueError(f"{n.name} is measured from a node that isn't an end of {e.name}")
                length = _len(_sub(self.position(e.b), self.position(e.a)))
                if not END_GAP <= n.distance <= length - END_GAP:
                    raise ValueError(f"{n.name} would fall off the end of {e.name}")

    # ---- making nodes --------------------------------------------------------------------------------
    def _id(self, prefix):
        i = f"{prefix}{self.next_id}"
        self.next_id += 1
        return i

    def _name(self, prefix, used):
        n = 1
        while f"{prefix}{n}" in used:
            n += 1
        return f"{prefix}{n}"

    def add_node(self, point):
        for n in self.nodes:  # a point on an existing node is that node
            if _len(_sub(self.position(n.id), point)) < MERGE:
                return n.id
        n = Node(self._id("n"), self._name("N", {x.name for x in self.nodes}), point=tuple(float(c) for c in point))
        self.nodes.append(n)
        return n.id

    def _node_on(self, eid, point):
        """A node where `point` projects onto timber `eid`, measured from its end `a`; an end itself if close."""
        e = self.edge(eid)
        a, b = self.position(e.a), self.position(e.b)
        d = _unit(_sub(b, a))
        t = _dot(_sub(point, a), d)
        length = _len(_sub(b, a))
        if t < END_GAP + MERGE:
            return e.a
        if t > length - END_GAP - MERGE:
            return e.b
        n = Node(self._id("n"), self._name("N", {x.name for x in self.nodes}), on=eid, origin=e.a, distance=t)
        self.nodes.append(n)
        return n.id

    def node_from(self, spec):
        """{"node": id} | {"point": xyz} | {"on": edge id, "point": xyz}"""
        if "node" in spec:
            return self.node(spec["node"]).id
        if "on" in spec:
            return self._node_on(spec["on"], tuple(spec["point"]))
        return self.add_node(tuple(spec["point"]))

    def _anchor(self, nid, corner):
        """Measure an on-timber node from `corner` (an end of its timber), keeping where it is."""
        n = self.node(nid)
        if n.on is None or n.origin == corner:
            return
        d = _len(_sub(self.position(nid), self.position(corner)))
        self.nodes[self.nodes.index(n)] = replace(n, origin=corner, distance=d)

    # ---- edges ---------------------------------------------------------------------------------------
    def add_edge(self, a_spec, b_spec, type=None, depth=None, thickness=None):
        a, b = self.node_from(a_spec), self.node_from(b_spec)
        if a == b:
            raise ValueError("a timber needs two different ends")
        pa, pb = self.position(a), self.position(b)
        if type is None:
            v = _sub(pb, pa)
            type = "post" if math.hypot(v[0], v[1]) <= LOCK else "beam" if abs(v[2]) <= LOCK else None
        corner = self._corner(a, b)
        if type is None:  # sloping: a brace if it closes a corner triangle, else a rafter
            type = "brace" if corner else "rafter"
        if type not in TYPES:
            raise ValueError(f"unknown timber type {type!r}")
        if type == "rafter" and not self._slopes(pa, pb):
            raise ValueError("a rafter slopes: plumb is a post, level a beam")
        if type == "brace" and not (self._slopes(pa, pb) and corner):
            raise ValueError(BRACE_RULE)
        dd, dt = DEFAULT_SIZE[type]
        e = Edge(self._id("m"), self._name(PREFIX[type], {x.name for x in self.edges}), a, b, type,
                 float(depth or dd), float(thickness or dt), lock="run" if type == "rafter" else "drop")
        self.edges.append(e)
        if corner:  # a timber between two timbers that meet at a corner is set out from that corner (N1-N4-N5)
            self._anchor(a, corner)
            self._anchor(b, corner)
        return e

    def _corner(self, a, b):
        """The one node shared by the timbers nodes a and b sit on, if both sit on timbers that meet there; else None."""
        na, nb = self.node(a), self.node(b)
        if not (na.on and nb.on):
            return None
        ea, eb = self.edge(na.on), self.edge(nb.on)
        shared = {ea.a, ea.b} & {eb.a, eb.b}
        return shared.pop() if len(shared) == 1 else None

    @staticmethod
    def _slopes(pa, pb):
        v = _sub(pb, pa)
        return math.hypot(v[0], v[1]) > LOCK and abs(v[2]) > LOCK

    def change_edge(self, eid, type=None, depth=None, thickness=None, length=None):
        if length is not None:
            self.set_length(eid, length)
        e = self.edge(eid)
        changes = {k: float(v) for k, v in (("depth", depth), ("thickness", thickness)) if v is not None}
        if type is not None and type != e.type:
            if type not in TYPES:
                raise ValueError(f"unknown timber type {type!r}")
            if type == "brace" and not (self._slopes(self.position(e.a), self.position(e.b)) and self.setout(eid)):
                raise ValueError(BRACE_RULE)
            changes.update(type=type, name=self._name(PREFIX[type], {x.name for x in self.edges if x.id != eid}))
        self.edges[self.edges.index(e)] = replace(e, **changes)

    def set_length(self, eid, length):
        """Make a timber `length` long c-c by sliding one end along it: the end fewer timbers meet at (a post's foot,
        a beam's open end), else the second end. An end sitting on another timber can't leave it, so the other end moves."""
        e = self.edge(eid)
        if self.setout(eid):
            raise ValueError("a set-out brace's length follows its drop, run and angle: type one of those")
        keep, move = self._ends(eid)
        keep = self.position(keep)
        u = _unit(_sub(self.position(move), keep))
        self.move_node(move, tuple(k + float(length) * c for k, c in zip(keep, u)))

    def _ends(self, eid):
        """(the end that stays, the end that moves) when a timber is edited by a typed value: the end fewer timbers meet
        at moves (a post's foot, a beam's open end), on a tie the second end; an end sitting on another timber stays."""
        e = self.edge(eid)
        meets = lambda nid: sum(nid in (g.a, g.b) for g in self.edges)
        movable = [n for n in sorted((e.b, e.a), key=meets) if self.node(n).point is not None]
        if not movable:
            raise ValueError("both ends sit on other timbers: move those nodes instead")
        return (e.a if movable[0] == e.b else e.b), movable[0]

    # ---- rafter pitch --------------------------------------------------------------------------------
    def pitch(self, eid):
        """{"pitch", "run", "rise", "lock"} of a rafter (pitch in degrees from level; run in plan, rise up), else None."""
        e = self.edge(eid)
        if e.type != "rafter":
            return None
        d = _sub(self.position(e.b), self.position(e.a))
        run, rise = math.hypot(d[0], d[1]), abs(d[2])
        return {"pitch": math.degrees(math.atan2(rise, run)), "run": run, "rise": rise, "lock": e.lock}

    def set_pitch(self, eid, pitch=None, run=None, rise=None, lock=None):
        """Type one of pitch / run / rise: the locked one stays and the third follows; typing the locked one keeps the
        pitch (with the pitch locked, the run stays). The end fewer timbers meet at moves (`_ends`)."""
        now = self.pitch(eid)
        if now is None:
            raise ValueError("only a rafter has a pitch")
        e = self.edge(eid)
        if lock is not None:
            if lock not in ("pitch", "run", "rise"):
                raise ValueError(f"unknown lock {lock!r}")
            e = replace(e, lock=lock)
            self.edges[self.edges.index(self.edge(eid))] = e
        typed = {k: float(v) for k, v in (("pitch", pitch), ("run", run), ("rise", rise)) if v is not None}
        if len(typed) > 1:
            raise ValueError("type one value at a time")
        if not typed:
            return
        (key, value), = typed.items()
        keep = e.lock if key != e.lock else ("pitch" if e.lock != "pitch" else "run")
        v = {key: value, keep: now[keep]}
        if "pitch" in v and not 0 < v["pitch"] < 90:
            raise ValueError("a rafter's pitch is between 0° and 90°: level is a beam, plumb a post")
        if "rise" not in v:
            v["rise"] = v["run"] * math.tan(math.radians(v["pitch"]))
        if "run" not in v:
            v["run"] = v["rise"] / math.tan(math.radians(v["pitch"]))
        fixed, move = self._ends(eid)
        f, m = self.position(fixed), self.position(move)
        h = _unit((m[0] - f[0], m[1] - f[1], 0.0))
        up = 1.0 if m[2] >= f[2] else -1.0
        self.move_node(move, (f[0] + h[0] * v["run"], f[1] + h[1] * v["run"], f[2] + up * v["rise"]))

    def straighten_options(self, eid):
        """The axes a timber that isn't straight is close enough to straighten to: within max_lean of plumb or level."""
        if self.straight(eid):
            return []
        e = self.edge(eid)
        d = _sub(self.position(e.b), self.position(e.a))
        length = _len(d)
        off_plumb = math.degrees(math.atan2(math.hypot(d[0], d[1]), abs(d[2])))
        limit = max_lean(length)
        return [a for a, off in (("vertical", off_plumb), ("horizontal", 90 - off_plumb)) if off <= limit]

    def straighten(self, eid, axis):
        """Make a timber plumb (axis "vertical": a post) or level ("horizontal": a beam). The end more timbers meet at
        stays; the other moves square under or beside it. An end sitting on another timber stays, so the other moves."""
        if axis not in ("vertical", "horizontal"):
            raise ValueError(f"straighten vertical or horizontal, not {axis!r}")
        e = self.edge(eid)
        if e.type == "brace":
            raise ValueError("a brace slopes by design")
        if self.straight(eid) and (e.type == "post") == (axis == "vertical"):
            return
        if axis not in self.straighten_options(eid):
            raise ValueError(f"{e.name} is too far from {'plumb' if axis == 'vertical' else 'level'} to straighten")
        keep, move = self._ends(eid)
        f, m = self.position(keep), self.position(move)
        self.change_edge(eid, type="post" if axis == "vertical" else "beam")
        self.move_node(move, (f[0], f[1], m[2]) if axis == "vertical" else (m[0], m[1], f[2]))

    def delete_edge(self, eid):
        e = self.edge(eid)
        for g in self.edges:
            if g.type == "brace" and eid in (self.node(g.a).on, self.node(g.b).on):
                raise ValueError(f"{g.name} is braced against {e.name}: delete {g.name} first")
        for n in list(self.nodes):  # nodes on this timber stay where they are, as free nodes
            if n.on == eid:
                self.nodes[self.nodes.index(n)] = Node(n.id, n.name, point=self.position(n.id))
        self.edges.remove(e)
        self.joints = [j for j in self.joints if eid not in j.members]  # a joint can't outlive its timbers
        used = {x for g in self.edges for x in (g.a, g.b)}
        self.nodes = [n for n in self.nodes if n.id in used]

    def move_node(self, nid, point):
        """Move a node. Posts stay plumb and beams level, so the far ends of its posts follow it across, the far ends
        of its beams follow it up and down, and so on through the frame. A node on a timber slides along it instead."""
        n = self.node(nid)
        if n.point is not None:
            straight = {e.id for e in self.edges if self.straight(e.id)}  # a timber already off doesn't drag others
            self.nodes[self.nodes.index(n)] = replace(n, point=tuple(float(c) for c in point))
            queue, moved = [nid], {nid}
            while queue:
                cur = queue.pop()
                p = self.position(cur)
                for e in self.edges:
                    if e.type not in ("post", "beam") or e.id not in straight or cur not in (e.a, e.b):
                        continue
                    far = self.node(e.b if cur == e.a else e.a)
                    if far.id in moved or far.point is None:  # an end on another timber can't follow: validate decides
                        continue
                    q = far.point
                    new = (q[0], q[1], p[2]) if e.type == "beam" else (p[0], p[1], q[2])
                    if new != q:
                        self.nodes[self.nodes.index(far)] = replace(far, point=new)
                        moved.add(far.id)
                        queue.append(far.id)
            return
        o = self.position(n.origin)  # a node on a timber slides along it
        e = self.edge(n.on)
        other = self.position(e.b if n.origin == e.a else e.a)
        self.nodes[self.nodes.index(n)] = replace(n, distance=_dot(_sub(point, o), _unit(_sub(other, o))))

    # ---- brace set-out -------------------------------------------------------------------------------
    def setout(self, eid):
        """For a brace set out from a corner, (corner, drop node, run node, corner angle); else None.
        The drop node is the one on the steeper timber (the post)."""
        e = self.edge(eid)
        na, nb = self.node(e.a), self.node(e.b)
        if not (na.on and nb.on and na.origin == nb.origin):
            return None
        c = self.position(na.origin)
        ua, ub = _unit(_sub(self.position(na.id), c)), _unit(_sub(self.position(nb.id), c))
        drop, run = (na, nb) if abs(ua[2]) >= abs(ub[2]) else (nb, na)
        theta = math.acos(max(-1.0, min(1.0, _dot(ua, ub))))
        return na.origin, drop.id, run.id, theta

    def brace(self, eid):
        """{"drop", "run", "angle", "lock"} of a set-out brace (angle in degrees, from the beam), else None."""
        s = self.setout(eid)
        if s is None:
            return None
        _, dn, rn, theta = s
        drop, run = self.node(dn).distance, self.node(rn).distance
        # law of sines in the triangle corner-drop-run: angle at the run node, between brace and beam
        alpha = math.atan2(drop * math.sin(theta), run - drop * math.cos(theta))
        return {"drop": drop, "run": run, "angle": math.degrees(alpha), "lock": self.edge(eid).lock}

    def set_brace(self, eid, drop=None, run=None, angle=None, lock=None):
        """Type one of drop / run / angle: the locked one stays and the third follows. Typing the locked one
        keeps the angle (the brace grows or shrinks in proportion); with the angle locked, the drop stays."""
        s = self.setout(eid)
        if s is None:
            raise ValueError("this brace isn't set out from a corner")
        _, dn, rn, theta = s
        e = self.edge(eid)
        if lock is not None:
            if lock not in ("drop", "run", "angle"):
                raise ValueError(f"unknown lock {lock!r}")
            e = replace(e, lock=lock)
            self.edges[self.edges.index(self.edge(eid))] = e
        typed = {k: v for k, v in (("drop", drop), ("run", run), ("angle", angle)) if v is not None}
        if len(typed) > 1:
            raise ValueError("type one value at a time")
        if not typed:
            return
        (key, value), = typed.items()
        now = self.brace(eid)
        keep = e.lock if key != e.lock else ("angle" if e.lock != "angle" else "drop")
        known = {key: float(value), keep: now[keep]}
        d, r, a = known.get("drop"), known.get("run"), known.get("angle")
        if a is not None:
            alpha = math.radians(a)
            other = math.pi - theta - alpha  # the angle at the drop node
            if not (0 < alpha and other > 0):
                raise ValueError(f"a brace can't make {a:.1f}° here")
            if d is not None:
                r = d * math.sin(other) / math.sin(alpha)
            else:
                d = r * math.sin(alpha) / math.sin(other)
        if d is None or r is None or d <= 0 or r <= 0:
            raise ValueError("that set-out isn't possible")
        self.nodes[self.nodes.index(self.node(dn))] = replace(self.node(dn), distance=d)
        self.nodes[self.nodes.index(self.node(rn))] = replace(self.node(rn), distance=r)

    # ---- saving --------------------------------------------------------------------------------------
    def to_json(self):
        return json.dumps({"schema": SCHEMA, "next_id": self.next_id,
                           "frames": [asdict(f) for f in self.frames],
                           "nodes": [asdict(n) for n in self.nodes],
                           "edges": [asdict(e) for e in self.edges],
                           "joints": [asdict(j) for j in self.joints]}, indent=1)

    @classmethod
    def from_json(cls, text):
        d = json.loads(text)
        if d.get("schema") == 1:
            return cls._from_schema_1(d)
        if d.get("schema") != SCHEMA:
            raise ValueError(f"unknown document schema {d.get('schema')!r}")
        return cls([Frame2D(f["name"], tuple(f["origin"]), tuple(f["xaxis"]), tuple(f["yaxis"])) for f in d["frames"]],
                   [Node(n["id"], n["name"], tuple(n["point"]) if n["point"] is not None else None, n["on"], n["origin"], n["distance"])
                    for n in d["nodes"]],
                   [Edge(**e) for e in d["edges"]],
                   [JointRef(j["kind"], tuple(j["members"]), j["params"]) for j in d["joints"]],
                   d["next_id"])

    @classmethod
    def _from_schema_1(cls, d):
        """Phase 4 saves: free timbers. Ends that meet become one node; types come from direction."""
        doc = cls([Frame2D(f["name"], tuple(f["origin"]), tuple(f["xaxis"]), tuple(f["yaxis"])) for f in d["frames"]],
                  next_id=d["next_id"])
        for m in d["members"]:
            a, b = doc.add_node(tuple(m["start"])), doc.add_node(tuple(m["end"]))
            v = _unit(_sub(doc.position(b), doc.position(a)))
            t = "post" if abs(v[2]) > 0.999 else "beam" if abs(v[2]) < 0.001 else "brace"
            doc.edges.append(Edge(m["id"], m["name"], a, b, t, float(m["height"]), float(m["width"])))
        # a brace's ends were free points: put each one that lies on another timber's centreline onto that timber
        used = lambda nid: sum(nid in (g.a, g.b) for g in doc.edges)
        for e in [g for g in doc.edges if g.type == "brace"]:
            for nid in (e.a, e.b):
                p = doc.position(nid)
                for h in doc.edges:
                    if h.type == "brace" or used(nid) > 1:
                        continue
                    ha, hb = doc.position(h.a), doc.position(h.b)
                    u = _unit(_sub(hb, ha))
                    t = _dot(_sub(p, ha), u)
                    foot = tuple(c + k * t for c, k in zip(ha, u))
                    if END_GAP <= t <= _len(_sub(hb, ha)) - END_GAP and _len(_sub(p, foot)) < MERGE:
                        n = doc.node(nid)
                        doc.nodes[doc.nodes.index(n)] = Node(n.id, n.name, on=h.id, origin=h.a, distance=t)
                        break
            corner = doc._corner(e.a, e.b)
            if corner:
                doc._anchor(e.a, corner)
                doc._anchor(e.b, corner)
            else:  # not a triangle, so not a brace: nearly plumb or level is a post or beam to straighten, else a rafter
                v = _sub(doc.position(e.b), doc.position(e.a))
                off_plumb = math.degrees(math.atan2(math.hypot(v[0], v[1]), abs(v[2])))
                limit = max_lean(_len(v))
                t = "post" if off_plumb <= limit else "beam" if 90 - off_plumb <= limit else "rafter"
                doc.edges[doc.edges.index(e)] = replace(e, type=t, lock="run" if t == "rafter" else e.lock,
                                                        name=doc._name(PREFIX[t], {g.name for g in doc.edges if g.id != e.id}))
        doc.joints = [JointRef(j["kind"], tuple(j["members"]), j["params"]) for j in d["joints"]]
        return doc

    def save(self, path):
        """Atomic: a crash mid-write leaves the previous file whole."""
        folder = os.path.dirname(os.path.abspath(path))
        fd, tmp = tempfile.mkstemp(dir=folder, prefix=".frame-", suffix=".json")
        with os.fdopen(fd, "w") as f:
            f.write(self.to_json())
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)

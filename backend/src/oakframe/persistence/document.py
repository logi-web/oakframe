"""The frame document: frames, members and joints. It is the source of truth; the compas model is rebuilt
from it on every change. Saved as our own JSON with a schema version, not compas's save format (C20, C82)."""
import json
import os
import tempfile
from dataclasses import asdict, dataclass, field, replace

from oakframe.datum.frame2d import Frame2D
from oakframe.members.member import JointRef, Member

SCHEMA = 1


@dataclass
class Document:
    frames: list = field(default_factory=list)
    members: list = field(default_factory=list)
    joints: list = field(default_factory=list)
    next_id: int = 1

    def member(self, member_id):
        for m in self.members:
            if m.id == member_id:
                return m
        raise KeyError(member_id)

    def add_member(self, start, end, width, height):
        m = Member(f"m{self.next_id}", self._name(start, end), tuple(start), tuple(end), width, height)
        self.next_id += 1
        self.members.append(m)
        return m

    def change_member(self, member_id, **changes):
        i = self.members.index(self.member(member_id))
        self.members[i] = replace(self.members[i], **{k: tuple(v) if k in ("start", "end") else v for k, v in changes.items()})
        return self.members[i]

    def delete_member(self, member_id):
        self.members.remove(self.member(member_id))
        self.joints = [j for j in self.joints if member_id not in j.members]  # a joint can't outlive its members

    def _name(self, start, end):
        d = [b - a for a, b in zip(start, end)]
        vertical = abs(d[2]) > 0.999 * sum(c * c for c in d) ** 0.5
        prefix = "P" if vertical else "B"
        used = {m.name for m in self.members}
        n = 1
        while f"{prefix}{n}" in used:
            n += 1
        return f"{prefix}{n}"

    def to_json(self):
        return json.dumps({"schema": SCHEMA, "next_id": self.next_id,
                           "frames": [asdict(f) for f in self.frames],
                           "members": [asdict(m) for m in self.members],
                           "joints": [asdict(j) for j in self.joints]}, indent=1)

    @classmethod
    def from_json(cls, text):
        d = json.loads(text)
        if d.get("schema") != SCHEMA:  # shortcut: one schema so far; add migrations when it changes
            raise ValueError(f"unknown document schema {d.get('schema')!r}")
        return cls([Frame2D(f["name"], tuple(f["origin"]), tuple(f["xaxis"]), tuple(f["yaxis"])) for f in d["frames"]],
                   [Member(m["id"], m["name"], tuple(m["start"]), tuple(m["end"]), m["width"], m["height"]) for m in d["members"]],
                   [JointRef(j["kind"], tuple(j["members"]), j["params"]) for j in d["joints"]],
                   d["next_id"])

    def save(self, path):
        """Atomic: a crash mid-write leaves the previous file whole."""
        folder = os.path.dirname(os.path.abspath(path))
        fd, tmp = tempfile.mkstemp(dir=folder, prefix=".frame-", suffix=".json")
        with os.fdopen(fd, "w") as f:
            f.write(self.to_json())
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)

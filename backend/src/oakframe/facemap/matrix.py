"""Run the face-mapping matrix: build each case, write BTLx, read it back, translate faces to carpenter words.

python -m oakframe.facemap.matrix   prints the matrix and exits non-zero on any failure.
"""
import sys
from dataclasses import dataclass

from oakframe.export.readback import read
from oakframe.facemap.table import CASES, INVARIANT
from oakframe.kernel.build import build_btlx

COS_1_DEG = 0.99985


def word(words, v):
    hits = [w for d, w in words.items() if sum(a * b for a, b in zip(d, v)) > COS_1_DEG]
    return hits[0] if hits else f"? {tuple(round(c, 3) for c in v)}"


def match_part(part, members):
    """The drawn member whose centreline segment holds this part's midpoint."""
    a = part.axis_point()
    p = [a[i] + part.x[i] * part.length / 2 for i in range(3)]  # the midpoint, so collinear members don't collide
    hits = []
    for i, m in enumerate(members):
        d = [e - s for s, e in zip(m.start, m.end)]
        n = sum(c * c for c in d) ** 0.5
        d = [c / n for c in d]
        if abs(sum(a * b for a, b in zip(d, part.x))) < COS_1_DEG:
            continue
        w = [a - b for a, b in zip(p, m.start)]
        t = sum(a * b for a, b in zip(w, d))
        if -0.5 <= t <= n + 0.5 and sum((a - t * b) ** 2 for a, b in zip(w, d)) ** 0.5 < 0.5:
            hits.append(i)
    if len(hits) != 1:
        raise AssertionError(f"part with midpoint {p} matches {len(hits)} drawn members")
    return hits[0]


@dataclass
class Row:
    case: str
    group: str
    member: str
    processing: str
    rs: int
    face: str
    at: str
    expect_face: str
    expect_at: str
    ok: bool = True


def run_case(case, **joint_kwargs):
    xml, normals = build_btlx(case.joint, case.members, **joint_kwargs)
    rows, seen = [], []
    for part in read(xml):
        i = match_part(part, case.members)
        m = case.members[i]
        for rs in range(1, 7):  # the read-back's frame convention must agree with compas's own ref_sides
            assert max(abs(a - b) for a, b in zip(part.normal(rs), normals[i][rs - 1])) < 1e-6, (m.name, rs)
        for pr in part.processings:
            # StartX runs along the end face on RS5/RS6 (spec p.5), so it can't say which end
            at = "UNSUPPORTED: end-face processing" if pr.ref_plane_id in (5, 6) else word(m.words, part.end_toward(pr.start_x))
            exp = next((e for e in case.expect if (e.member, e.processing) == (m.name, pr.name)), None)
            seen.append(exp)
            rows.append(Row(case.name, case.group, m.name, pr.name, pr.ref_plane_id, word(m.words, part.normal(pr.ref_plane_id)),
                            at, exp.face if exp else "NOT IN SPEC", exp.at if exp else "NOT IN SPEC"))
    for e in case.expect:
        if e not in seen:
            rows.append(Row(case.name, case.group, e.member, e.processing, 0, "MISSING", "MISSING", e.face, e.at))
    return rows, xml


def judge(rows):
    invariant = {}
    for r in rows:
        if r.expect_face == INVARIANT:
            invariant.setdefault((r.group, r.member, r.processing), set()).add(r.face)
    for r in rows:
        if r.expect_face == INVARIANT:
            face_ok = len(invariant[(r.group, r.member, r.processing)]) == 1
        elif isinstance(r.expect_face, tuple):
            face_ok = r.face in r.expect_face
        else:
            face_ok = r.face == r.expect_face
        r.ok = face_ok and not r.face.startswith("?") and r.at == r.expect_at
    return rows


def run():
    return judge([r for c in CASES for r in run_case(c)[0]])


def main():
    rows = run()
    for r in rows:
        print(f"{'PASS' if r.ok else 'FAIL'}  {r.case:72s} {r.member:5s} {r.processing:13s} RS{r.rs}  {r.face:18s} @ {r.at:11s}"
              f"  spec: {' or '.join(r.expect_face) if isinstance(r.expect_face, tuple) else r.expect_face} @ {r.expect_at}")
    bad = sum(not r.ok for r in rows)
    print(f"\n{len(rows) - bad}/{len(rows)} rows pass")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

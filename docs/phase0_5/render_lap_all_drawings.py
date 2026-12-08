import sys
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from oakframe.facemap.table import CASES
from oakframe.facemap.matrix import run_case

SHORT = 1200.0
LIGHT, DARK = "#e3c39d", "#a87a4c"
order = [("near", "from", "from"), ("near", "to", "to"), ("near", "from", "to"), ("near", "to", "from"),
         ("far", "from", "to"), ("far", "to", "from"), ("far", "from", "from"), ("far", "to", "to")]

def find(hand, b1, b2):
    n = f"lap | {hand} corner, post up, B1 {b1} corner, B2 {b2} corner"
    return next(c for c in CASES if c.name == n)

def shorten(m, corner):
    s, e = m.start, m.end
    far = e if (s[0], s[1]) == corner else s
    d = [(far[i] - corner[i]) / 3000 * SHORT for i in range(2)]
    tip = (corner[0] + d[0], corner[1] + d[1])
    return ((corner, tip) if (s[0], s[1]) == corner else (tip, corner))

fig, axes = plt.subplots(2, 4, figsize=(20, 11))
for ax, (hand, d1, d2) in zip(axes.flat, order):
    case = find(hand, d1, d2)
    rows = run_case(case)[0]
    b1face = next(r.face for r in rows if r.member == "B1" and r.processing == "Lap")
    top = "B2" if b1face == "top" else "B1"
    ok = top == "B2"
    corner = (case.members[0].start[0], 0.0) if case.members[0].start[1] == 0 and case.members[0].start[0] in (0.0, 3000.0) and \
        (case.members[0].start[0], case.members[0].start[1]) == (case.members[1].start[0], case.members[1].start[1]) or \
        (case.members[0].start[0], case.members[0].start[1]) == (case.members[1].end[0], case.members[1].end[1]) else (case.members[0].end[0], 0.0)
    segs = {m.name: shorten(m, corner) for m in case.members}
    cols = {"B1": LIGHT, "B2": DARK}
    for name in sorted(segs, key=lambda n: n == top):  # draw the top plate last, over the other
        (sx, sy), (ex, ey) = segs[name]
        x0, x1 = sorted((sx, ex)); y0, y1 = sorted((sy, ey))
        ax.add_patch(plt.Rectangle((x0 - 100, y0 - 100), x1 - x0 + 200, y1 - y0 + 200, fc=cols[name], ec="k",
                                   lw=2.5 if name == top else 1, zorder=3 if name == top else 1))
        ax.annotate("", (ex, ey), (sx, sy), arrowprops=dict(arrowstyle="-|>", color="blue", lw=2, mutation_scale=18), zorder=5)
        ax.plot(sx, sy, "o", color="blue", zorder=5)
        mx, my = (sx + ex) / 2, (sy + ey) / 2
        ax.text(mx + (0 if x0 != x1 else 150), my + (150 if x0 != x1 else 0), name, fontsize=12, weight="bold", ha="center", va="center", zorder=6)
    cx = corner[0]
    tc = "#7a4f24" if top == "B2" else "#b07a2a"
    ax.text(cx, -330, f"{top} on top", ha="center", fontsize=14, weight="bold", color=tc)
    ax.set_title(f"{hand} corner\nB1 drawn {d1} the corner, B2 drawn {d2} it", fontsize=11)
    ax.set_xlim(cx - 1450, cx + 1450); ax.set_ylim(-450, 1350); ax.set_aspect("equal"); ax.set_xticks([]); ax.set_yticks([])
    for sp in ax.spines.values(): sp.set_edgecolor(tc); sp.set_linewidth(2)
fig.suptitle("Lapped corner with the compas default: every way of drawing the two plates (plan). Blue dot = where drawing started.\n"
             "Both results are valid joints. The problem: the drawing direction picks the top plate (thick outline), not the carpenter.\n"
             "Fix: the carpenter chooses the top plate and our code sets compas's flip from that choice. Post direction makes no difference.", fontsize=12)
fig.tight_layout(rect=(0, 0, 1, 0.93)); fig.savefig(sys.argv[1], dpi=100)

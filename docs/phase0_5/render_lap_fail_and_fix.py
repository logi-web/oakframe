import sys
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from compas.geometry import Line, Point
from compas_timber.connections import LLapJoint
from compas_timber.elements import Beam
from compas_timber.model import TimberModel
from oakframe.kernel.build import MM
from oakframe.facemap.table import CASES
from oakframe.facemap.matrix import run_case, judge

NAME = "lap | near corner, post up, B1 to corner, B2 from corner"
case = next(c for c in CASES if c.name == NAME)
SHORT = 1200.0  # plates shortened for the picture; same directions as the test case

def scaled(m):
    s, e = list(m.start), list(m.end)
    corner = (0.0, 0.0)
    if (s[0], s[1]) == corner: e = [s[i] + (e[i] - s[i]) * SHORT / 3000 for i in range(3)]
    else: s = [e[i] + (s[i] - e[i]) * SHORT / 3000 for i in range(3)]
    return s, e

def tris(g):
    mesh = g.to_viewmesh(); mesh = mesh[0] if isinstance(mesh, tuple) else mesh
    v, f = mesh.to_vertices_and_faces(); return [[v[i] for i in face] for face in f]

def panel(ax, flip):
    rows = judge(run_case(case, flip_lap_side=flip)[0])  # read-back on the full-length test case
    lap = {r.member: r for r in rows if r.processing == "Lap"}
    ok = all(r.ok for r in lap.values())
    upper = "B1" if lap["B1"].face == "bed" else "B2"
    m = TimberModel(tolerance=MM); beams = {}
    for mem in case.members:
        s, e = scaled(mem); b = Beam.from_centerline(Line(Point(*s), Point(*e)), mem.width, mem.height)
        m.add_element(b); beams[mem.name] = (b, s, e)
    LLapJoint.create(m, beams["B1"][0], beams["B2"][0], flip_lap_side=flip); assert not m.process_joinery()
    LIFT = 400
    for name, col in (("B1", "#e3c39d"), ("B2", "#a87a4c")):
        b, s, e = beams[name]; dz = LIFT if name == upper else 0
        ax.add_collection3d(Poly3DCollection([[(p[0], p[1], p[2] + dz) for p in t] for t in tris(b.geometry)],
                                             facecolors=col, edgecolors="#00000040", linewidths=0.3))
    ax.set_xlim(-300, 1200); ax.set_ylim(-300, 1200); ax.set_zlim(2100, 3600)
    ax.set_box_aspect((1, 1, 1)); ax.view_init(elev=24, azim=-125); ax.set_axis_off()
    head = ("FIX: same drawing, kernel sets flip_lap_side=True" if flip else "FAILING: compas default (flip_lap_side=False)")
    ax.set_title(f"{head}\n{upper} ends up on top, lifted {LIFT} mm to show it", color="green" if ok else "#c0201a", fontsize=12)
    ax.text2D(0.02, 0.02,
              f"Read back from the BTLx:\n"
              f"  B1 lap on its {lap['B1'].face} (RS{lap['B1'].rs})   spec: top\n"
              f"  B2 lap on its {lap['B2'].face} (RS{lap['B2'].rs})   spec: bed\n"
              f"  {'PASS' if ok else 'FAIL'}: B1 must be the lower plate",
              transform=ax.transAxes, family="monospace", fontsize=9, color="green" if ok else "#c0201a")

fig = plt.figure(figsize=(19, 8.5))
gs = fig.add_gridspec(1, 3, width_ratios=[0.6, 1, 1])
pl = fig.add_subplot(gs[0])
for mem, col in zip(case.members, ("#e3c39d", "#a87a4c")):
    s, e = scaled(mem)
    x0, x1 = sorted((s[0], e[0])); y0, y1 = sorted((s[1], e[1]))
    pl.add_patch(plt.Rectangle((x0 - 100, y0 - 100), x1 - x0 + 200, y1 - y0 + 200, fc=col, ec="k"))
    pl.annotate("", (e[0], e[1]), (s[0], s[1]), arrowprops=dict(arrowstyle="-|>", color="blue", lw=2.5, mutation_scale=22))
    pl.plot(s[0], s[1], "o", color="blue"); pl.text(s[0] + 40, s[1] + 40, f"{mem.name} start", color="blue")
pl.text(600, -230, "wall X", ha="center", color="grey"); pl.text(-230, 600, "wall Y", va="center", rotation=90, color="grey")
pl.set_aspect("equal"); pl.set_xlim(-350, 1300); pl.set_ylim(-350, 1300); pl.grid(alpha=.2)
pl.set_title("How the plates were drawn (plan)\nB1 toward the corner, B2 away from it", fontsize=12)
panel(fig.add_subplot(gs[1], projection="3d"), False)
panel(fig.add_subplot(gs[2], projection="3d"), True)
fig.suptitle("One of the 16 failing lap cases: near corner, post up. light = B1 (wall X, should be lower), dark = B2 (wall Y, should be upper)", fontsize=13)
fig.subplots_adjust(top=0.86, left=0.03, right=0.99, wspace=0.05)
fig.savefig(sys.argv[1], dpi=110)

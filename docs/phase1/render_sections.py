"""Volumes vs hand calc, pairwise interference, plan + elevation sections of the phase 1 corner."""
import sys, itertools
from oakframe.kernel.shims import tenon_trim, mortise_start_depth; tenon_trim.install(); mortise_start_depth.install()
from compas.geometry import Box, Frame, Point, Line
from compas_brep import Brep
from compas_timber.elements import Beam
from compas_timber.model import TimberModel
from oakframe.kernel.build import MM
from oakframe.kernel.corner import CornerTenonThroughLap
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, Patch

m = TimberModel(tolerance=MM)
p1 = Beam.from_centerline(Line(Point(0,0,0), Point(0,0,2400)), 200, 200)
b1 = Beam.from_centerline(Line(Point(0,0,2500), Point(3000,0,2500)), 200, 200)
b2 = Beam.from_centerline(Line(Point(0,0,2500), Point(0,3000,2500)), 200, 200)
for b in (p1,b1,b2): m.add_element(b)
CornerTenonThroughLap.create(m, p1, b1, b2, top_plate="b"); assert not m.process_joinery()
s = 200/3
expect = {"P1": 200*200*2400 + s*s*150, "B1": 200*200*3100 - 200*200*100 - s*s*100, "B2": 200*200*3100 - 200*200*100 - s*s*50}
G = {"B1": b1.geometry, "B2": b2.geometry, "P1": p1.geometry}  # post drawn last
for b in (p1, b1, b2): print("debug_info", b.debug_info)
for k, g in G.items():
    print(f"{k} volume {g.volume:14.1f}  expected {expect[k]:14.1f}  diff {g.volume-expect[k]:10.1f}")
for a, c in itertools.combinations(G, 2):
    inter = Brep.from_boolean_intersection(G[a], G[c]); v = sum(x.volume for x in inter) if inter else 0.0
    print(f"interference {a}&{c}: {v:.1f} mm3")

COL = {"P1": "#c8a165", "B1": "#5b8fd0", "B2": "#5fb04a"}
def section(ax, slab, proj, keep, lim, title):
    for k, g in G.items():
        for part in Brep.from_boolean_intersection(g, slab):
            mesh = part.to_viewmesh(); mesh = mesh[0] if isinstance(mesh, tuple) else mesh
            v, f = mesh.to_vertices_and_faces()
            for face in f:
                pts = [v[i] for i in face]
                if all(keep(p) for p in pts):
                    ax.add_patch(Polygon([proj(p) for p in pts], closed=True, fc=COL[k], ec=COL[k], lw=0.3))
    ax.set_xlim(*lim[0]); ax.set_ylim(*lim[1]); ax.set_aspect("equal"); ax.grid(alpha=.25); ax.set_title(title, fontsize=10)

fig, axes = plt.subplots(1, 5, figsize=(25, 6))
for ax, z in zip(axes[:3], (2350, 2450, 2525)):
    section(ax, Brep.from_box(Box(800, 800, 1, Frame(Point(150,150,z), [1,0,0], [0,1,0]))), lambda p: (p[0], p[1]),
            lambda p, z=z: p[2] > z, ((-250, 550), (-250, 550)), f"plan section z = {z} (x right, y up)")
section(axes[3], Brep.from_box(Box(800, 1, 800, Frame(Point(150,0,2400), [1,0,0], [0,1,0]))), lambda p: (p[0], p[2]),
        lambda p: p[1] < 0, ((-250, 550), (2100, 2700)), "elevation section y = 0 (through wall X, looking +y)")
section(axes[4], Brep.from_box(Box(1, 800, 800, Frame(Point(0,150,2400), [1,0,0], [0,1,0]))), lambda p: (p[1], p[2]),
        lambda p: p[0] > 0, ((-250, 550), (2100, 2700)), "elevation section x = 0 (through wall Y, looking -x)")
fig.legend([Patch(color=c) for c in COL.values()], ["P1 post", "B1 plate (wall X)", "B2 plate (wall Y, on top)"], loc="lower center", ncol=3)
import itertools
inter = []
for a, c in itertools.combinations(G, 2):
    r = Brep.from_boolean_intersection(G[a], G[c]); inter.append(f"{a}&{c} {sum(x.volume for x in r) if r else 0:.0f} mm3")
fig.suptitle("Phase 1: corner post tenon through lap (FIXTURE ONLY: square tenon 1/3 post width, centred, 150 mm long: through B1's half, 50 mm into B2)\n"
             "Measured interference: " + ", ".join(inter), fontsize=12)
plt.tight_layout(rect=(0, .06, 1, .94)); plt.savefig(sys.argv[1], dpi=100)

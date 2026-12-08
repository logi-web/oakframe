import sys
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from compas.geometry import Line, Point
from compas_timber.connections import LLapJoint
from compas_timber.elements import Beam
from compas_timber.model import TimberModel
from compas_timber.fabrication import BTLxWriter
from oakframe.kernel.build import MM

out = sys.argv[1]
m = TimberModel(tolerance=MM)
b1 = Beam.from_centerline(Line(Point(0, 0, 2500), Point(1200, 0, 2500)), 200, 200)  # shortened to 1200 for the picture
b2 = Beam.from_centerline(Line(Point(0, 0, 2500), Point(0, 1200, 2500)), 200, 200)
for b in (b1, b2): m.add_element(b)
LLapJoint.create(m, b1, b2); assert not m.process_joinery()
xml = BTLxWriter().model_to_xml(m)  # C31: before geometry
for b, n in ((b1, "B1"), (b2, "B2")):
    print(n, "blank length", round(b.blank_length, 3), "features", [f"{f.PROCESSING_NAME}@RS{f.ref_side_index+1}" for f in b.features])

def tris(g):
    mesh = g.to_viewmesh(); mesh = mesh[0] if isinstance(mesh, tuple) else mesh
    v, f = mesh.to_vertices_and_faces()
    return [[v[i] for i in face] for face in f]

def normal(t):
    a, b, c = t[0], t[1], t[2]
    u = [b[i]-a[i] for i in range(3)]; w = [c[i]-a[i] for i in range(3)]
    n = [u[1]*w[2]-u[2]*w[1], u[2]*w[0]-u[0]*w[2], u[0]*w[1]-u[1]*w[0]]
    l = sum(x*x for x in n) ** .5 or 1
    return [x/l for x in n]

fig = plt.figure(figsize=(20, 8))
LIFT = 350  # explode B2 upwards so both laps are visible
def view(pos, elev, title):
    ax = fig.add_subplot(1, 3, pos, projection="3d")
    for b, col, dz, enddir, endcoord in ((b1, "#d9b38c", 0, (-1, 0, 0), ("x", -100)), (b2, "#b98b5c", LIFT, (0, -1, 0), ("y", -100))):
        axis = 0 if endcoord[0] == "x" else 1
        faces, colors = [], []
        for t in tris(b.geometry):
            n = normal(t); c = sum(p[axis] for p in t) / len(t)
            is_end = sum(n[i]*enddir[i] for i in range(3)) > 0.99 and abs(c - endcoord[1]) < 1
            faces.append([(p[0], p[1], p[2] + dz) for p in t]); colors.append("#e0302a" if is_end else col)
        ax.add_collection3d(Poly3DCollection(faces, facecolors=colors, edgecolors="#00000030", linewidths=0.3))
    ax.set_xlim(-300, 1200); ax.set_ylim(-300, 1200); ax.set_zlim(2100, 3600)
    ax.set_box_aspect((1, 1, 1)); ax.view_init(elev=elev, azim=-125); ax.set_axis_off()
    ax.set_title(title)
    ax.text2D(0.02, 0.02, "light = B1, lower plate (wall X)\ndark = B2, upper plate (wall Y), lifted %d mm\nred = end-cut faces (JackRafterCut)" % LIFT, transform=ax.transAxes, fontsize=9)
view(1, 28, "From above: B1's lap is cut from the top")
view(2, -28, "From below: B2's lap is cut from underneath")

ax2 = fig.add_subplot(1, 3, 3)
ax2.add_patch(plt.Rectangle((-100, -100), 1300, 200, fc="#d9b38c", ec="k", alpha=.8))
ax2.add_patch(plt.Rectangle((-100, -100), 200, 1300, fc="#c49a6c", ec="k", alpha=.8))
ax2.plot([0, 1200], [0, 0], "b--", lw=1.5); ax2.plot([0, 0], [0, 1200], "b--", lw=1.5)
ax2.plot([0], [0], "bo")
ax2.annotate("drawn lines end at the\ncorner centre (blue)", (0, 0), (250, 300), arrowprops=dict(arrowstyle="->", color="b"), color="b")
ax2.plot([-100, -100], [-100, 100], color="#e0302a", lw=4)
ax2.plot([-100, 100], [-100, -100], color="#e0302a", lw=4)
ax2.annotate("B1 end cut, flush with\nthe outside of wall Y", (-100, 30), (-520, 380), arrowprops=dict(arrowstyle="->", color="#e0302a"), color="#e0302a")
ax2.annotate("B2 end cut, flush with\nthe outside of wall X", (40, -100), (300, -420), arrowprops=dict(arrowstyle="->", color="#e0302a"), color="#e0302a")
ax2.axhline(-100, color="grey", lw=.5, ls=":"); ax2.axvline(-100, color="grey", lw=.5, ls=":")
ax2.text(700, -160, "outside of wall X", color="grey", fontsize=8); ax2.text(-160, 700, "outside of wall Y", color="grey", rotation=90, fontsize=8)
ax2.text(450, 0, "B1", va="center"); ax2.text(0, 450, "B2", ha="center", rotation=90)
ax2.annotate("", (-100, 140), (0, 140), arrowprops=dict(arrowstyle="<->")); ax2.text(-95, 160, "100 mm\nextension", fontsize=8)
ax2.set_aspect("equal"); ax2.set_xlim(-600, 1250); ax2.set_ylim(-550, 1250)
ax2.set_title("Plan from above. compas extends each plate past the drawn end\nto the other wall's outside face, then cuts it square there")
ax2.grid(alpha=.2)
fig.tight_layout(); fig.savefig(out, dpi=110)

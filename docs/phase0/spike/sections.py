import sys
from compas.geometry import Box, Frame, Point
from compas_brep import Brep
patched = sys.argv[1] == "patched"
if patched:
    exec(open("patch_tenon.py").read())
from compas_timber.connections import CompositeJoint, LLapJoint, LTenonMortiseJoint
from compas_timber.fabrication import TenonShapeType as T
from models import model_b_beams
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon
m, post, px, py = model_b_beams()
m.add_joint(CompositeJoint([LLapJoint(px, py), LTenonMortiseJoint(post, px, height=200, tenon_shape=T.SQUARE), LTenonMortiseJoint(post, py, height=200, tenon_shape=T.SQUARE)]))
m.process_joinery()
COL = {"post": "#c8a165", "plate_x": "#5b8fd0", "plate_y": "#5fb04a"}
fig, axes = plt.subplots(1, 3, figsize=(16, 5.6))
for ax, z in zip(axes, (2350, 2450, 2550)):
    slab = Brep.from_box(Box(800, 800, 1, Frame(Point(150, 150, z), [1,0,0], [0,1,0])))
    for k, b in (("post", post), ("plate_x", px), ("plate_y", py)):
        for part in Brep.from_boolean_intersection(b.geometry, slab):
            mesh = part.to_viewmesh(); mesh = mesh[0] if isinstance(mesh, tuple) else mesh
            v, f = mesh.to_vertices_and_faces()
            for face in f:
                pts = [v[i] for i in face]
                if all(p[2] > z for p in pts):  # top faces of slab only
                    ax.add_patch(Polygon([(p[0], p[1]) for p in pts], closed=True, facecolor=COL[k], edgecolor="none", alpha=0.55))
    ax.set_xlim(-250, 550); ax.set_ylim(-250, 550); ax.set_aspect("equal")
    ax.axhline(0, color="#999", lw=0.5); ax.axvline(0, color="#999", lw=0.5)
    ax.set_title(f"plan section z = {z} mm", fontsize=11); ax.set_xlabel("x (mm)"); ax.set_ylabel("y (mm)")
from matplotlib.patches import Patch
fig.legend([Patch(color=c, alpha=0.55) for c in COL.values()], ["post", "plate_x (runs +x)", "plate_y (runs +y)"], loc="lower center", ncol=3)
fig.suptitle(("Model B via CompositeJoint — tenon trim bug PATCHED" if patched else "Model B via CompositeJoint — stock compas_timber 3.0.2") + "   (darker = two members overlap = interference)", fontsize=12)
plt.tight_layout(rect=(0, 0.06, 1, 0.95)); plt.savefig(sys.argv[2], dpi=110)

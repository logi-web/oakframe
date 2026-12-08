import sys
patched = sys.argv[1] == "patched"
if patched:
    exec(open("patch_tenon.py").read())
from compas.geometry import Point, Line, Box, Frame
from compas_brep import Brep
from compas_timber.connections import TTenonMortiseJoint
from compas_timber.fabrication import TenonShapeType as T, Drilling, BTLxWriter
from models import model_a_beams
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon
m, post, brace = model_a_beams()
j = TTenonMortiseJoint.create(m, brace, post, tenon_shape=T.SQUARE)
print("joinery errors:", m.process_joinery())
ten = brace.features[0]
print("tenon:", {k: round(getattr(ten, k), 2) for k in ("start_x", "start_y", "angle", "inclination", "rotation", "length", "width", "height")}, "RS", ten.ref_side_index + 1)
# peg: horizontal along y through mortise centre, 20 mm, 50 mm in from post face
mor = post.features[0]
peg_line = Line(Point(100 - 50, -150, 2400 - 60), Point(100 - 50, 150, 2400 - 60))
for b in (post, brace):
    try:
        d = Drilling.from_line_and_element(peg_line, b, 20)
        b.add_features(d)
    except Exception as e:
        print("drilling failed on", b.name, e)
w = BTLxWriter(); xml = w.model_to_xml(m); open(f"model_a_{sys.argv[1]}.btlx", "w").write(xml); print("  writer errors:", w.errors)
for b, n in ((post, "post"), (brace, "brace")):
    print(f"  {n}: features={[f.PROCESSING_NAME + '@RS' + str(f.ref_side_index + 1) for f in b.features]}  vol={b.geometry.volume:.0f}  debug={[str(x)[:80] for x in b.debug_info]}")
inter = Brep.from_boolean_intersection(post.geometry, brace.geometry)
print("  interference:", sum(p.volume for p in inter) if inter else 0.0)
# elevation section in the bent plane (y = 0): slab 1 mm thick, view along -y
fig, ax = plt.subplots(figsize=(7, 7))
slab = Brep.from_box(Box(1600, 1, 1600, Frame(Point(300, 0, 2000), [1, 0, 0], [0, 1, 0])))
for b, c in ((post, "#c8a165"), (brace, "#8e5a2b")):
    for part in Brep.from_boolean_intersection(b.geometry, slab):
        mesh = part.to_viewmesh(); mesh = mesh[0] if isinstance(mesh, tuple) else mesh
        v, f = mesh.to_vertices_and_faces()
        for face in f:
            pts = [v[i] for i in face]
            if all(p[1] < 0 for p in pts):
                ax.add_patch(Polygon([(p[0], p[2]) for p in pts], closed=True, facecolor=c, edgecolor="none", alpha=0.6))
ax.set_xlim(-300, 900); ax.set_ylim(1500, 2700); ax.set_aspect("equal"); ax.grid(lw=0.3)
ax.set_title(f"Model A elevation section y=0 ({'tenon bug patched' if patched else 'stock 3.0.2'})\npost light, brace dark; overlap = darker", fontsize=10)
ax.set_xlabel("x (mm)"); ax.set_ylabel("z (mm)")
plt.tight_layout(); plt.savefig(f"a_{sys.argv[1]}.png", dpi=110)

import sys, json
from compas_timber.connections import CompositeJoint, LLapJoint, LTenonMortiseJoint, XLapJoint
from compas_timber.fabrication import BTLxWriter
from compas_brep import Brep
from models import model_b_beams

def solid(b):
    return b.compute_elementgeometry(include_features=True)

def report(label, m, post, px, py, sub):
    cj = CompositeJoint(sub)
    m.add_joint(cj)
    errs = m.process_joinery()
    print(f"\n### {label}")
    print("joinery errors:", [str(e.debug_info)[:120] for e in errs])
    print("composite elements:", len(cj.elements), "topology:", cj.topology)
    names = {id(post): "post", id(px): "plate_x", id(py): "plate_y"}
    sol = {}
    for b in (post, px, py):
        print(f"  {names[id(b)]:8s} blank_length={b.blank_length:8.2f}  features={[f.PROCESSING_NAME + '@RS' + str(f.ref_side_index+1) for f in b.features]}")
        s = solid(b)
        sol[names[id(b)]] = s.transformed(b.modeltransformation) if False else None
        print(f"           debug_info={[str(d)[:100] for d in b.debug_info]}")
    # world-space solids for interference
    world = {}
    for b in (post, px, py):
        g = b.geometry   # compas_model: world geometry
        world[names[id(b)]] = g
        print(f"  {names[id(b)]:8s} volume={g.volume:14.1f}")
    import itertools
    for a, c in itertools.combinations(world, 2):
        inter = Brep.from_boolean_intersection(world[a], world[c])
        v = sum(x.volume for x in inter) if inter else 0.0
        print(f"  interference {a} & {c}: {v:12.1f} mm3")
    return m, world

which = sys.argv[1] if len(sys.argv) > 1 else "llap"
m, post, px, py = model_b_beams()
from compas_timber.fabrication import TenonShapeType as T
if which == "llap":
    sub = [LLapJoint(px, py), LTenonMortiseJoint(post, px, height=200), LTenonMortiseJoint(post, py, height=200)]
elif which == "llap_rot":
    sub = [LLapJoint(px, py), LTenonMortiseJoint(post, px, height=200, tenon_shape=T.SQUARE, rotation=90), LTenonMortiseJoint(post, py, height=200, tenon_shape=T.SQUARE)]
elif which == "llap_square":
    sub = [LLapJoint(px, py), LTenonMortiseJoint(post, px, height=200, tenon_shape=T.SQUARE), LTenonMortiseJoint(post, py, height=200, tenon_shape=T.SQUARE)]
m, world = report(which, m, post, px, py, sub)
import pickle
w = BTLxWriter()
xml = w.model_to_xml(m)
open(f"model_b_{which}.btlx", "w").write(xml)
print("writer errors:", w.errors)
# save meshes for rendering
out = {}
for k, g in world.items():
    mesh = g.to_viewmesh()
    mesh = mesh[0] if isinstance(mesh, tuple) else mesh
    v, f = mesh.to_vertices_and_faces()
    out[k] = {"v": v, "f": f}
json.dump(out, open(f"model_b_{which}_mesh.json", "w"))

import math
from compas.geometry import Box, Frame, Cylinder, Point, Vector
from compas_brep import Brep
b1 = Brep.from_box(Box(200, 200, 200, Frame.worldXY()))
cyl = Cylinder(30, 400, Frame(Point(0,0,0), Vector(1,0,0), Vector(0,1,0)))
res = b1 - Brep.from_cylinder(cyl)
print("result parts:", len(res), "solid:", res[0].is_solid, "valid:", res[0].is_valid)
exp = 200**3 - math.pi*30**2*200
print(f"drilled volume {res[0].volume:.3f}  expected {exp:.3f}  err {abs(res[0].volume-exp):.2e}")
assert len(res)==1 and abs(res[0].volume-exp) < 1.0
m = res[0].to_viewmesh() if hasattr(res[0],'to_viewmesh') else None
print("tessellated:", m.number_of_vertices() if not isinstance(m,tuple) else m[0].number_of_vertices(), "verts")
print("OK: OCC boolean via compas_brep")

from compas.geometry import Point, Line, Vector, Frame, Translation, Rotation
from compas_timber.model import TimberModel
from compas_timber.elements import Beam
from compas_timber.connections import TTenonMortiseJoint
from compas_timber.fabrication import TenonShapeType as T
from models import MM
import math

def run(label, xform):
    m = TimberModel(tolerance=MM)
    # main beam along world X ending at x=1000 into a cross beam along Y at x=1100
    main = Beam.from_centerline(Line(Point(0, 0, 0), Point(1100, 0, 0)), 100, 200)
    cross = Beam.from_centerline(Line(Point(1100, -1000, 0), Point(1100, 1000, 0)), 200, 200)
    for b in (main, cross):
        b.transformation = xform * b.transformation if xform else b.transformation
        m.add_element(b)
    TTenonMortiseJoint.create(m, main, cross, tenon_shape=T.SQUARE, height=80)
    print(label, "errors", m.process_joinery())
    g = main.geometry
    body = main.blank_length  # blank, then minus what's beyond shoulder plus tenon
    f = main.features[0]
    print(f"  {label}: main volume {g.volume:.1f}; tenon box {f.width}x{f.length}x{f.height} = {f.width*f.length*f.height:.0f}; debug={main.debug_info}")
    return g.volume

v0 = run("identity  ", None)
v1 = run("translated", Translation.from_vector([5000, 3000, 0]))
v2 = run("rotated   ", Rotation.from_axis_and_angle([0, 1, 0], -math.pi/2))
print("delta translated:", v1 - v0, " delta rotated:", v2 - v0)

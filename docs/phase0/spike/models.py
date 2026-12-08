"""Spike only. Model A (brace into post) and Model B (corner post, two lapped plates)."""
from compas.geometry import Point, Line, Vector
from compas.tolerance import Tolerance
from compas_timber.model import TimberModel
from compas_timber.elements import Beam

MM = Tolerance(unit="MM", absolute=1e-6)

def model_b_beams():
    m = TimberModel(tolerance=MM)
    post_top = 2400.0
    plate_axis_z = post_top + 100.0          # 200 deep plates sit on post top
    post = Beam.from_centerline(Line(Point(0, 0, 0), Point(0, 0, post_top)), 200, 200, z_vector=Vector(1, 0, 0), name="post")
    plate_x = Beam.from_centerline(Line(Point(0, 0, plate_axis_z), Point(3000, 0, plate_axis_z)), 200, 200, name="plate_x")
    plate_y = Beam.from_centerline(Line(Point(0, 0, plate_axis_z), Point(0, 3000, plate_axis_z)), 200, 200, name="plate_y")
    for b in (post, plate_x, plate_y):
        m.add_element(b)
    return m, post, plate_x, plate_y

def model_a_beams():
    m = TimberModel(tolerance=MM)
    post = Beam.from_centerline(Line(Point(0, 0, 0), Point(0, 0, 3000)), 200, 200, z_vector=Vector(1, 0, 0), name="post")
    # brace 100 x 150, 45 deg, centreline ends on the post axis at z=2400
    brace = Beam.from_centerline(Line(Point(900, 0, 1500), Point(0, 0, 2400)), 100, 150, z_vector=Vector(1, 0, 1), name="brace")
    for b in (post, brace):
        m.add_element(b)
    return m, post, brace

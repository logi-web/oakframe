"""C40/C41 shim: compas_timber 3.0.2 Mortise.volume_from_params_and_beam ignores StartDepth
(mortise.py:498-524), so a mortise that starts below its reference face (BTLx spec p.56: at the floor
of a housing or lap) is drawn at the face instead. Geometry only: the BTLx StartDepth is written
correctly. Canary: tests/test_shims.py.
"""
from compas.geometry import Line, Point, Translation
from compas_timber.fabrication.mortise import Mortise

_upstream = Mortise.volume_from_params_and_beam


def upstream_has_bug():
    """Behavioural: the upstream volume doesn't move when StartDepth changes."""
    from compas_timber.elements import Beam

    beam = Beam.from_centerline(Line(Point(0, 0, 0), Point(1000, 0, 0)), 100, 100)
    lows = [_upstream(Mortise(start_x=500, start_y=50, start_depth=d, length=40, width=40, depth=20), beam).aabb.zmin
            for d in (0.0, 10.0)]
    return abs(lows[0] - lows[1]) < 1e-6


def _volume(self, beam):
    volume = _upstream(self, beam)
    if self.start_depth:
        normal = self.frame_from_params_and_beam(beam).normal  # outward from the reference face, same space as the volume
        volume.transform(Translation.from_vector(normal * -self.start_depth))
    return volume


def install():
    if not upstream_has_bug():
        raise RuntimeError("Mortise.volume_from_params_and_beam changed upstream: re-check C40 before using this shim")
    Mortise.volume_from_params_and_beam = _volume

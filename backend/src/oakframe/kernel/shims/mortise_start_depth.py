"""C40/C41 shim: compas_timber 3.0.2 Mortise.volume_from_params_and_beam ignores StartDepth
(mortise.py:498-524), so a mortise that starts below its reference face (BTLx spec p.56: at the floor
of a housing or lap) is drawn at the face instead. Geometry only: the BTLx StartDepth is written
correctly. Canary: tests/test_shims.py.
"""
import inspect

from compas.geometry import Translation
from compas_timber.fabrication.mortise import Mortise

_upstream = Mortise.volume_from_params_and_beam


def upstream_has_bug():
    return "start_depth" not in inspect.getsource(_upstream)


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

"""C40/C41 shim: compas_timber 3.0.2 Tenon.apply trims the beam-local tenon volume against
model-space ref_sides (tenon.py:580), so the tenon vanishes from the solid unless the beam sits at
the origin. Geometry only: BTLx parameters are unaffected. Canary: tests/test_shims.py.
"""
import compas_timber.fabrication.tenon as _tenon

BUG = "        for frame in beam.ref_sides[:4]:\n"
FIX = "        for frame in [f.transformed(beam.transformation_to_local()) for f in beam.ref_sides[:4]]:\n"


def upstream_has_bug():
    return open(_tenon.__file__).read().count(BUG) == 1


def install():
    if getattr(_tenon.Tenon.apply, "_oakframe_shim", False):
        return
    src = open(_tenon.__file__).read()
    if src.count(BUG) != 1:
        raise RuntimeError("tenon.py changed upstream: re-check C40 before using this shim")
    ns = dict(vars(_tenon))
    exec(compile(src.replace(BUG, FIX), _tenon.__file__, "exec"), ns)
    _tenon.Tenon.apply = ns["Tenon"].apply  # keep the class itself, so isinstance and the writer are untouched
    _tenon.Tenon.apply._oakframe_shim = True

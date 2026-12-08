# Monkeypatch only for diagnosis: express the trim frames in beam-local space.
import compas_timber.fabrication.tenon as tn
src = open(tn.__file__).read()
old = "        for frame in beam.ref_sides[:4]:\n"
new = "        for frame in [f.transformed(beam.transformation_to_local()) for f in beam.ref_sides[:4]]:\n"
assert src.count(old) == 1
code = compile(src.replace(old, new), tn.__file__, "exec")
exec(code, tn.__dict__)
import compas_timber.fabrication as fab
fab.Tenon = tn.Tenon
import compas_timber.connections.mortise_tenon as mt
mt.Tenon = tn.Tenon
exec(open("frame_test.py").read())

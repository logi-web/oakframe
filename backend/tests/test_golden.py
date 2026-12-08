"""Golden BTLx files. A failure here is the signal, not the obstacle (C0): never regenerate to make it pass.
A golden file changes only after a human has looked at the new geometry, and the commit message says why."""
from pathlib import Path

from fixtures.model_b.build import build
from test_model_b import export

from oakframe.export.canonical import canonicalise

GOLDEN = Path(__file__).parent / "fixtures" / "model_b" / "model_b.btlx"


def test_model_b_matches_golden():
    assert canonicalise(export(build()[0])) == GOLDEN.read_text()

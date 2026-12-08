"""Human-run only. Writes the current Model B export over the golden file and prints the diff.
Run it only after a human has looked at the new geometry and confirmed it; the commit message must say why (C0).
Usage, from backend/: python tools/regen_golden.py"""
import difflib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "tests"))
from test_golden import GOLDEN  # noqa: E402
from test_model_b import build, canonicalise, export  # noqa: E402

old = GOLDEN.read_text() if GOLDEN.exists() else ""
new = canonicalise(export(build()[0]))
sys.stdout.writelines(difflib.unified_diff(old.splitlines(True), new.splitlines(True), "golden", "current"))
GOLDEN.write_text(new)
print("\nwrote", GOLDEN, "- unchanged" if old == new else "- CHANGED: say in the commit who confirmed the geometry and why")

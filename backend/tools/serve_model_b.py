"""Dev server: Model B on http://127.0.0.1:8000/api/scene for the viewport (frontend/ proxies /api here).
Usage, from backend/: python tools/serve_model_b.py"""
import sys
from pathlib import Path

import uvicorn

sys.path.insert(0, str(Path(__file__).parents[1] / "tests"))
from fixtures.model_b.build import FRAMES, build  # noqa: E402

from oakframe.api.app import create_app  # noqa: E402

uvicorn.run(create_app(build()[1], FRAMES), host="127.0.0.1", port=8000)

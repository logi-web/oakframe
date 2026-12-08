"""Dev server for the viewport (frontend/ proxies /api here): http://127.0.0.1:8000
Opens the frame document at the given path, or starts it as Model B if the file doesn't exist.
Usage, from backend/: python tools/serve.py [path, default ~/.oakframe/frame.json]"""
import os
import sys
from pathlib import Path

import uvicorn

sys.path.insert(0, str(Path(__file__).parents[1] / "tests"))
from fixtures.model_b.build import document  # noqa: E402

from oakframe.api.app import Store, create_app  # noqa: E402

path = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser("~/.oakframe/frame.json")
os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
uvicorn.run(create_app(Store(path, document)), host="127.0.0.1", port=8000)

# oakframe

Design traditional oak frames and export BTLx for a Hundegger CNC. Built on compas_timber 3.0.2.

## Try it

You need Python 3.11, Node 22 and [uv](https://docs.astral.sh/uv/) (or plain `pip`).

Backend, in one terminal:

```bash
cd backend
uv venv --python 3.11 .venv
uv pip install --python .venv/bin/python -e ".[test]"
.venv/bin/python tools/serve.py
```

Front end, in a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Then open http://127.0.0.1:5173.

The frame is saved in `~/.oakframe/frame.json` after every change, and starts as Model B (a corner post with two
lapped plates). To start over, stop the backend and delete that file. To try a separate frame, give
`tools/serve.py` a path.

### Using it

- **3D**: left-drag to orbit, scroll to zoom toward the pointer, right-drag to pan.
- **wall X / wall Y**: true elevations of each wall. Draw and edit here.
- **Draw timber**: click the start, then the end. Points snap to timber ends or a 50 mm grid. Esc stops.
- **Select**: click a timber. In a wall view, drag its square end handles. The section buttons
  (depth × thickness) change it. Delete removes it.
- **Reference sides**: shows the BTLx RS1–RS6 of every part, as the exported file has them.
- A timber drawn **red** has a joint that couldn't be made. The status line at the bottom says why.

## Tests

```bash
cd backend && .venv/bin/python -m pytest -q
```

Project rules are in `CONSTRAINTS.md`, words in `GLOSSARY.md`, and each phase's findings in `docs/`.

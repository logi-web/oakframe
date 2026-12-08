# Phase 2: viewport

## What it does

- The backend serves `GET /api/scene`: for each member, the triangles and outline edges of its solid **with all joinery
  cut** (the same compas solid that phase 1 checked by sections), plus the wall/bent frames (`backend/src/oakframe/api/app.py`,
  `kernel/mesh.py`).
- The front end (`frontend/`, Vite + TypeScript + three.js 0.187) shows:
  - **3D**: a perspective view to orbit, over the framing floor (1 m grid). Zoom goes toward the pointer, so a joint
    can be zoomed straight into.
  - **One elevation per wall** (wall X, wall Y): orthographic and square to the wall plane, so shapes are true and
    nothing is foreshortened. You can pan and zoom but not rotate, because a turned elevation is no longer an
    elevation. Each wall is seen from outside the building.
- A member whose cut compas couldn't make is drawn **red** and named at the bottom. compas otherwise drops the
  failed cut silently and draws the beam whole (C40).

Evidence: `evidence/view_3D.png`, `evidence/view_wall_X.png`, `evidence/view_wall_Y.png`. These come from
`screenshot_views.cjs` running against the live servers, with no console errors.

## Checks

- `tests/test_api.py`: the scene has every member and frame. Each mesh's enclosed volume equals that member's cut solid
  to within 1 mm³, so a missing tenon, lap or mortise in the display fails the test. A cut that compas fails to make is
  reported.
- `npx tsc --noEmit` is clean, and so is `npm run build`.
- By eye, wall X from outside: post on the left, B1 to the right. At the corner, B2's end shows above B1's lap line.
  Wall Y from outside, mirrored: post on the right, with B2 running over the corner on top. The 3D close-up matches.

## Shortcuts (marked in code)

- Wall frames are plain dicts in the Model B fixture (`FRAMES`) until the datum package (`Frame2D`) exists, in phase 4.
- The TypeScript scene types are hand-written. They get replaced by the OpenAPI-generated client once there's more than
  one route.
- The dev server serves the Model B fixture only (`backend/tools/serve_model_b.py`). Vite proxies `/api` to it.

## Not in this phase

Reference-side overlay (phase 3), drawing and editing (phase 4), node box (phase 6), section planes, member labels.

## Run it

```
cd backend && python tools/serve.py               # http://127.0.0.1:8000 (see README.md)
cd frontend && npm install && npm run dev        # http://127.0.0.1:5173
```

import { defineConfig } from "vite";

// the backend dev server (backend/tools/serve_model_b.py) answers /api
export default defineConfig({ server: { proxy: { "/api": "http://127.0.0.1:8000" } } });

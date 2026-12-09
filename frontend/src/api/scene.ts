// shortcut: hand-written to match backend oakframe/api/app.py; replace with the OpenAPI-generated client when routes grow
export type Vec3 = [number, number, number];
export type TimberType = "post" | "beam" | "brace" | "rafter";
export type Lock = "drop" | "run" | "angle";
export interface Side { rs: number; centre: Vec3; normal: Vec3; span: number; processings: string[] }
export interface Overlay { sides: Side[]; origin: Vec3; xaxis: Vec3; length: number }
export interface Brace { drop: number; run: number; angle: number; lock: Lock }
export type PitchLock = "pitch" | "run" | "rise";
export interface Pitch { pitch: number; run: number; rise: number; lock: PitchLock }
export interface Member {
  id: string; name: string; type: TimberType; a: string; b: string; start: Vec3; end: Vec3;
  depth: number; thickness: number; length: number; cut_length: number; straight: boolean; straighten: ("vertical" | "horizontal")[]; brace: Brace | null; pitch: Pitch | null;
  positions: number[]; triangles: number[]; edges: number[][]; failures: string[]; overlay: Overlay | null;
}
export interface Node { id: string; name: string; point: Vec3; on: string | null; origin: string | null }
export interface Frame { name: string; origin: Vec3; xaxis: Vec3; yaxis: Vec3 }
export interface Scene { members: Member[]; nodes: Node[]; frames: Frame[]; export_error: string | null }
/** One end of a new timber: an existing node, a point on a timber, or a free point. */
export type End = { node: string } | { on: string; point: Vec3 } | { point: Vec3 };

async function call(method: string, path: string, body?: unknown): Promise<Scene> {
  const r = await fetch(path, {
    method, headers: body ? { "Content-Type": "application/json" } : {}, body: body ? JSON.stringify(body) : undefined,
  });
  if (!r.ok) {
    const detail = (await r.json().catch(() => null))?.detail;
    // pydantic answers a list of problems; our own refusals answer one sentence
    throw new Error(Array.isArray(detail) ? detail.map((d) => d.msg.replace(/^Value error, /, "")).join("; ") : detail ?? `HTTP ${r.status}`);
  }
  return r.json();
}

export const fetchScene = () => call("GET", "/api/scene");
export const addEdge = (a: End, b: End) => call("POST", "/api/edges", { a, b });
export const changeEdge = (id: string, c: { type?: TimberType; depth?: number; thickness?: number; length?: number }) => call("PATCH", `/api/edges/${id}`, c);
export const setBrace = (id: string, c: { drop?: number; run?: number; angle?: number; lock?: Lock }) => call("PATCH", `/api/edges/${id}/brace`, c);
export const straighten = (id: string, axis: "vertical" | "horizontal") => call("POST", `/api/edges/${id}/straighten`, { axis });
export const setPitch = (id: string, c: { pitch?: number; run?: number; rise?: number; lock?: PitchLock }) => call("PATCH", `/api/edges/${id}/pitch`, c);
export const deleteEdge = (id: string) => call("DELETE", `/api/edges/${id}`);
export const moveNode = (id: string, point: Vec3) => call("PATCH", `/api/nodes/${id}`, { point });

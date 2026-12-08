// shortcut: hand-written to match backend oakframe/api/app.py; replace with the OpenAPI-generated client when routes grow
export type Vec3 = [number, number, number];
export interface Side { rs: number; centre: Vec3; normal: Vec3; span: number; processings: string[] }
export interface Overlay { sides: Side[]; origin: Vec3; xaxis: Vec3; length: number }
export interface Member {
  id: string; name: string; start: Vec3; end: Vec3; width: number; height: number;
  positions: number[]; triangles: number[]; edges: number[][]; failures: string[]; overlay: Overlay | null;
}
export interface Frame { name: string; origin: Vec3; xaxis: Vec3; yaxis: Vec3 }
export interface Scene { members: Member[]; frames: Frame[]; export_error: string | null }
export interface MemberChange { start?: Vec3; end?: Vec3; width?: number; height?: number }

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
export const addMember = (m: Required<MemberChange>) => call("POST", "/api/members", m);
export const changeMember = (id: string, c: MemberChange) => call("PATCH", `/api/members/${id}`, c);
export const deleteMember = (id: string) => call("DELETE", `/api/members/${id}`);

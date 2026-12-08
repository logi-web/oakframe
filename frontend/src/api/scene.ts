// shortcut: hand-written to match backend oakframe/api/app.py; replace with the OpenAPI-generated client when routes grow
export type Vec3 = [number, number, number];
export interface Member { name: string; positions: number[]; triangles: number[]; edges: number[][]; failures: string[] }
export interface Frame { name: string; origin: Vec3; xaxis: Vec3; yaxis: Vec3 }
export interface Scene { members: Member[]; frames: Frame[] }

export async function fetchScene(): Promise<Scene> {
  const r = await fetch("/api/scene");
  if (!r.ok) throw new Error(`scene: HTTP ${r.status}`);
  return r.json();
}

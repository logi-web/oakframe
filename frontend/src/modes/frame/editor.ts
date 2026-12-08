import * as THREE from "three";
import type { Member, MemberChange, Scene, Vec3 } from "../../api/scene";
import type { View } from "../../scene/view";

const GRID = 50;      // mm: drawn points land on the framing-floor grid ...
const SNAP_PX = 12;   // ... unless a timber end is this close on screen
const CLICK_PX = 4;   // a press that moves less than this is a click, not a pan
const INK = 0x1d3f8f;

export type Tool = "select" | "draw";

export interface EditorHost {
  view: View;
  scene(): Scene;
  add(start: Vec3, end: Vec3): Promise<void>;
  change(id: string, c: MemberChange): Promise<void>;
  remove(id: string): Promise<void>;
  say(text: string): void;
  selected(id: string | null): void;
}

const v3 = (p: Vec3) => new THREE.Vector3(...p);
const mm = (p: THREE.Vector3): Vec3 => [Math.round(p.x * 10) / 10, Math.round(p.y * 10) / 10, Math.round(p.z * 10) / 10];

/** Draw and edit timbers in the wall elevation; select and delete anywhere. */
export class Editor {
  tool: Tool = "select";
  selection: string | null = null;
  private start: THREE.Vector3 | null = null;   // first click of a timber being drawn
  private drag: { id: string; end: "start" | "end" } | null = null;
  private down: { x: number; y: number } | null = null;

  constructor(private host: EditorHost) {
    const el = host.view.renderer.domElement;
    el.addEventListener("pointerdown", (e) => this.onDown(e));
    el.addEventListener("pointermove", (e) => this.onMove(e));
    el.addEventListener("pointerup", (e) => this.onUp(e));
    window.addEventListener("keydown", (e) => this.onKey(e));
  }

  setTool(t: Tool) {
    this.tool = t;
    this.cancel();
    if (t === "draw") this.host.say(this.host.view.frame ? "Click where the timber starts." : "Open a wall to draw in it.");
  }

  select(id: string | null) {
    this.selection = id;
    this.host.view.select(id);
    this.host.selected(id);
    this.showHandles();
  }

  /** Call after the scene changes or the view switches. */
  refresh() {
    if (this.selection && !this.member(this.selection)) this.selection = null;
    this.select(this.selection);
  }

  cancel() {
    this.start = null;
    this.drag = null;
    this.host.view.controls.enabled = true;
    this.showHandles();
  }

  private member(id: string): Member | undefined {
    return this.host.scene().members.find((m) => m.id === id);
  }

  /** True when a world point lies on the wall being viewed (within 1 mm). */
  private onPlane(p: THREE.Vector3): boolean {
    const f = this.host.view.frame;
    if (!f) return false;
    const n = new THREE.Vector3().crossVectors(v3(f.xaxis), v3(f.yaxis)).normalize();
    return Math.abs(p.clone().sub(v3(f.origin)).dot(n)) < 1;
  }

  /** The pointer on the wall's plane, snapped to a timber end on that plane or else to the grid. */
  private snapped(e: PointerEvent): { p: THREE.Vector3; to: string } | null {
    const view = this.host.view, f = view.frame, raw = view.planePoint(e);
    if (!f || !raw) return null;
    const mouse = new THREE.Vector2(e.clientX, e.clientY);
    let best: { p: THREE.Vector3; d: number; to: string } | null = null;
    for (const m of this.host.scene().members) {
      if (this.drag && m.id === this.drag.id) continue; // don't snap an end onto itself
      for (const q of [v3(m.start), v3(m.end)]) {
        if (!this.onPlane(q)) continue;
        const d = view.toScreen(q).distanceTo(mouse);
        if (d < SNAP_PX && (!best || d < best.d)) best = { p: q, d, to: `end of ${m.name}` };
      }
    }
    if (best) return best;
    const o = v3(f.origin), x = v3(f.xaxis).normalize(), y = v3(f.yaxis).normalize();
    const rel = raw.clone().sub(o);
    const u = Math.round(rel.dot(x) / GRID) * GRID, v = Math.round(rel.dot(y) / GRID) * GRID;
    return { p: o.addScaledVector(x, u).addScaledVector(y, v), to: "grid" };
  }

  private onDown(e: PointerEvent) {
    if (e.button !== 0) return;
    this.down = { x: e.clientX, y: e.clientY };
    const m = this.selection ? this.member(this.selection) : undefined;
    if (this.tool !== "select" || !m || !this.host.view.frame || !this.onPlane(v3(m.start)) || !this.onPlane(v3(m.end))) return;
    const mouse = new THREE.Vector2(e.clientX, e.clientY);
    for (const end of ["start", "end"] as const) {
      if (this.host.view.toScreen(v3(m[end])).distanceTo(mouse) < SNAP_PX) {
        this.drag = { id: m.id, end };
        this.host.view.controls.enabled = false; // the press moves the end, not the view
        this.host.view.renderer.domElement.setPointerCapture(e.pointerId); // released off the canvas still ends it
        return;
      }
    }
  }

  private onMove(e: PointerEvent) {
    if (this.drag) {
      const s = this.snapped(e), m = this.member(this.drag.id);
      if (!s || !m) return;
      const other = v3(this.drag.end === "start" ? m.end : m.start);
      this.preview(other, s.p, s.to);
    } else if (this.tool === "draw" && this.start) {
      const s = this.snapped(e);
      if (s) this.preview(this.start, s.p, s.to);
    } else if (this.tool === "draw" && this.host.view.frame) {
      const s = this.snapped(e);
      if (s) this.mark(s.p);
    }
  }

  private async onUp(e: PointerEvent) {
    if (e.button !== 0) return;
    const click = this.down && Math.hypot(e.clientX - this.down.x, e.clientY - this.down.y) < CLICK_PX;
    this.down = null;
    if (this.drag) {
      const { id, end } = this.drag, s = this.snapped(e);
      this.cancel();
      if (!click) {
        if (s) await this.host.change(id, { [end]: mm(s.p) });
        return;
      }
      // a click on a handle selects whatever is there, e.g. the next timber whose end sits on it
    }
    if (!click) return; // that was a pan or an orbit
    if (this.tool === "select") return this.select(this.host.view.pick(e));
    const s = this.snapped(e);
    if (!s) return this.host.say("Open a wall to draw in it.");
    if (!this.start) {
      this.start = s.p;
      this.host.say(`Started at the ${s.to}. Click where it ends. Esc to stop.`);
      return;
    }
    const start = this.start;
    this.start = null;
    this.showHandles();
    await this.host.add(mm(start), mm(s.p));
  }

  private onKey(e: KeyboardEvent) {
    if (e.key === "Escape") { this.cancel(); this.host.say(""); }
    if ((e.key === "Delete" || e.key === "Backspace") && this.selection && !(e.target instanceof HTMLInputElement)) {
      const id = this.selection;
      this.select(null);
      this.host.remove(id);
    }
  }

  private preview(a: THREE.Vector3, b: THREE.Vector3, to: string) {
    const marks = this.host.view.marks;
    marks.clear();
    const line = new THREE.Line(new THREE.BufferGeometry().setFromPoints([a, b]),
      new THREE.LineDashedMaterial({ color: INK, dashSize: 60, gapSize: 40, depthTest: false, transparent: true }));
    line.computeLineDistances();
    marks.add(withOrder(line));
    this.mark(b, false);
    this.host.say(`${Math.round(a.distanceTo(b))} mm, snapped to the ${to}. Click to place, Esc to stop.`);
  }

  private mark(p: THREE.Vector3, clear = true) {
    if (clear) this.host.view.marks.clear();
    this.host.view.marks.add(points([p], 0xffffff, 9), points([p], INK, 7));
  }

  /** Square handles on the ends of the selected timber, when it lies in the wall being viewed. */
  private showHandles() {
    const marks = this.host.view.marks;
    marks.clear();
    const m = this.selection ? this.member(this.selection) : undefined;
    if (!m || !this.onPlane(v3(m.start)) || !this.onPlane(v3(m.end))) return;
    marks.add(points([v3(m.start), v3(m.end)], INK, 14), points([v3(m.start), v3(m.end)], 0xffffff, 8));
  }
}

function points(ps: THREE.Vector3[], color: number, size: number): THREE.Points {
  return withOrder(new THREE.Points(new THREE.BufferGeometry().setFromPoints(ps),
    new THREE.PointsMaterial({ color, size, sizeAttenuation: false, depthTest: false, transparent: true })));
}

/** Marks draw after everything else, labels included, so a handle is never hidden. */
function withOrder<T extends THREE.Object3D>(o: T): T {
  o.renderOrder = 999;
  return o;
}

import * as THREE from "three";
import type { End, Member, Node, Scene, Vec3 } from "../../api/scene";
import { label } from "../../scene/label";
import type { View } from "../../scene/view";

const GRID = 50;      // mm: drawn points land on the framing-floor grid ...
const SNAP_PX = 12;   // ... unless a node or a timber's centreline is this close on screen
const CLICK_PX = 4;   // a press that moves less than this is a click, not a pan
const INK = 0x1d3f8f;
const DIM = "#9a3412";

export type Tool = "select" | "draw" | "measure";

export interface EditorHost {
  view: View;
  scene(): Scene;
  add(a: End, b: End): Promise<void>;
  move(node: string, point: Vec3): Promise<void>;
  remove(id: string): Promise<void>;
  say(text: string): void;
  selected(id: string | null): void;
  /** A measurement between two nodes was made (or cleared, with null). */
  measured(a: Node | null, b: Node | null): void;
}

/** Where a click landed: the end it gives a new timber, the point, and what it snapped to, in words. */
interface Snap { end: End; p: THREE.Vector3; to: string }

const v3 = (p: Vec3) => new THREE.Vector3(...p);
const mm = (p: THREE.Vector3): Vec3 => [Math.round(p.x * 10) / 10, Math.round(p.y * 10) / 10, Math.round(p.z * 10) / 10];

/** Draw timbers between nodes in a flat view, drag nodes, select and delete anywhere. */
export class Editor {
  tool: Tool = "select";
  selection: string | null = null;
  private start: Snap | null = null;   // first click of a timber being drawn
  private drag: string | null = null;  // node being dragged
  private down: { x: number; y: number } | null = null;
  private measure: { a: string; b: string | null } | null = null;  // node ids, in click order

  constructor(private host: EditorHost) {
    const el = host.view.renderer.domElement;
    el.addEventListener("pointerdown", (e) => this.onDown(e));
    el.addEventListener("pointermove", (e) => this.onMove(e));
    el.addEventListener("pointerup", (e) => this.onUp(e));
    window.addEventListener("keydown", (e) => this.onKey(e));
  }

  setTool(t: Tool) {
    this.tool = t;
    this.measure = null;
    this.cancel();
    this.select(this.selection); // the panel goes back to the selected timber
    if (t === "measure") this.host.say("Click two nodes to measure between them. Works in any view.");
    if (t === "draw") this.host.say(this.host.view.frame ? "Click a node, a timber or the grid where the timber starts: that sets the drawing plane." : "Pick a flat view (Front, Top, …) to draw in it.");
  }

  select(id: string | null) {
    this.selection = id;
    this.host.view.select(id);
    this.host.selected(id);
    this.showSelection();
  }

  /** Call after the scene changes or the view switches. */
  refresh() {
    if (this.selection && !this.member(this.selection)) this.selection = null;
    if (this.measure && (!this.node(this.measure.a) || (this.measure.b && !this.node(this.measure.b)))) this.measure = null;
    if (this.measure) return this.showMeasure();
    this.select(this.selection);
  }

  cancel() {
    this.start = null;
    this.drag = null;
    this.host.view.controls.enabled = true;
    this.showSelection();
  }

  private member(id: string): Member | undefined {
    return this.host.scene().members.find((m) => m.id === id);
  }

  private node(id: string): Node | undefined {
    return this.host.scene().nodes.find((n) => n.id === id);
  }

  /** Before a timber is started or a node grabbed, anything facing this view snaps, whatever its depth; the point it
   * snaps to then sets the depth of the drawing plane (see `setDepth`). */
  private free(): boolean {
    return !this.start && !this.drag;
  }

  /** Move the drawing plane, keeping its direction, so it passes through p. */
  private setDepth(p: THREE.Vector3) {
    const f = this.host.view.frame;
    if (f) this.host.view.frame = { ...f, origin: mm(p) };
  }

  /** True when a timber runs square to the view direction, so it can be drawn on in this view. */
  private facing(a: THREE.Vector3, b: THREE.Vector3): boolean {
    const f = this.host.view.frame;
    if (!f) return false;
    const n = new THREE.Vector3().crossVectors(v3(f.xaxis), v3(f.yaxis)).normalize();
    return Math.abs(b.clone().sub(a).normalize().dot(n)) < 1e-6;
  }

  /** True when a world point lies on the drawing plane (within 1 mm). */
  private onPlane(p: THREE.Vector3): boolean {
    const f = this.host.view.frame;
    if (!f) return false;
    const n = new THREE.Vector3().crossVectors(v3(f.xaxis), v3(f.yaxis)).normalize();
    return Math.abs(p.clone().sub(v3(f.origin)).dot(n)) < 1;
  }

  /** The node nearest the pointer on screen, if one is within reach. */
  private nodeAt(e: PointerEvent): Node | null {
    const mouse = new THREE.Vector2(e.clientX, e.clientY);
    let best: Node | null = null, bestD = SNAP_PX, bestZ = Infinity;
    for (const n of this.host.scene().nodes) {
      if (!this.free() && !this.onPlane(v3(n.point))) continue;
      const d = this.host.view.toScreen(v3(n.point)).distanceTo(mouse);
      const z = v3(n.point).project(this.host.view.camera).z; // nodes stacked on screen (a post seen from above): nearest wins
      if (d < bestD - 1 || (d < bestD + 1 && d < SNAP_PX && z < bestZ)) { best = n; bestD = d; bestZ = z; }
    }
    return best;
  }

  /** The pointer on the drawing plane, snapped to a node, else onto a timber's centreline, else to the grid. */
  private snapped(e: PointerEvent): Snap | null {
    const view = this.host.view, f = view.frame, raw = view.planePoint(e);
    if (!f || !raw) return null;
    // a dragged node doesn't snap onto another: the backend moves it, it never merges two nodes
    const n = this.drag ? null : this.nodeAt(e);
    if (n) return { end: { node: n.id }, p: v3(n.point), to: n.name };
    const mouse = new THREE.Vector2(e.clientX, e.clientY);
    let best: Snap | null = null, bestD = SNAP_PX;
    for (const m of this.host.scene().members) {
      const a = v3(m.start), b = v3(m.end);
      if (!this.facing(a, b) || (!this.free() && !this.onPlane(a))) continue;
      // the grid point along the centreline nearest the pointer, measured from the timber's start
      const dir = b.clone().sub(a).normalize();
      const along = Math.round(raw.clone().sub(a).dot(dir) / GRID) * GRID;
      if (along <= 0 || along >= m.length) continue;
      const q = a.clone().addScaledVector(dir, along);
      const onLine = new THREE.Line3(a, b).closestPointToPoint(raw, true, new THREE.Vector3());
      const d = view.toScreen(onLine).distanceTo(mouse);
      if (d >= bestD) continue;
      bestD = d;
      // grid rounding can land on a node already on this timber: use it, so the new timber shares it
      const there = this.drag ? undefined : this.host.scene().nodes.find((k) => v3(k.point).distanceTo(q) < 0.5);
      best = there ? { end: { node: there.id }, p: v3(there.point), to: there.name }
        : { end: { on: m.id, point: mm(q) }, p: q, to: `${m.name}, ${along} mm along` };
    }
    if (best) return best;
    const o = v3(f.origin), x = v3(f.xaxis).normalize(), y = v3(f.yaxis).normalize();
    const rel = raw.clone().sub(o);
    const u = Math.round(rel.dot(x) / GRID) * GRID, v = Math.round(rel.dot(y) / GRID) * GRID;
    const p = o.addScaledVector(x, u).addScaledVector(y, v);
    return { end: { point: mm(p) }, p, to: "grid" };
  }

  private onDown(e: PointerEvent) {
    if (e.button !== 0) return;
    this.down = { x: e.clientX, y: e.clientY };
    if (this.tool !== "select" || !this.host.view.frame) return;
    const n = this.nodeAt(e);
    if (!n) return;
    this.setDepth(v3(n.point));
    this.drag = n.id;
    this.host.view.controls.enabled = false; // the press moves the node, not the view
    this.host.view.renderer.domElement.setPointerCapture(e.pointerId); // released off the canvas still ends it
  }

  private onMove(e: PointerEvent) {
    if (this.drag) {
      const s = this.snapped(e), n = this.node(this.drag);
      if (s && n) this.preview(v3(n.point), s.p, `Moving ${n.name}: ${Math.round(v3(n.point).distanceTo(s.p))} mm`);
    } else if (this.tool === "draw" && this.start) {
      const s = this.snapped(e);
      if (s) this.preview(this.start.p, s.p, `${Math.round(this.start.p.distanceTo(s.p))} mm, to ${s.to}. Click to place, Esc to stop.`);
    } else if (this.tool === "draw" && this.host.view.frame) {
      const s = this.snapped(e);
      if (s) { this.host.view.clearMarks(); this.mark(s.p); }
    }
  }

  private async onUp(e: PointerEvent) {
    if (e.button !== 0) return;
    const click = this.down && Math.hypot(e.clientX - this.down.x, e.clientY - this.down.y) < CLICK_PX;
    this.down = null;
    if (this.drag) {
      const id = this.drag, s = this.snapped(e);
      this.cancel();
      if (!click) {
        if (s) await this.host.move(id, mm(s.p));
        return;
      }
      // a click on a node selects the timber under it
    }
    if (!click) return; // that was a pan or an orbit
    if (this.tool === "select") return this.select(this.host.view.pick(e));
    if (this.tool === "measure") {
      const n = this.nodeAt(e);
      if (!n) return this.host.say("Click on a node.");
      this.measure = !this.measure || this.measure.b ? { a: n.id, b: null } : { a: this.measure.a, b: n.id };
      if (this.measure.a === this.measure.b) this.measure.b = null;
      return this.showMeasure();
    }
    const s = this.snapped(e);
    if (!s) return this.host.say("Pick a flat view (Front, Top, …) to draw in it.");
    if (!this.start) {
      this.setDepth(s.p);
      this.start = s;
      this.host.say(`Started at ${s.to}. Click where it ends. Esc to stop.`);
      return;
    }
    const a = this.start.end;
    this.start = null;
    this.showSelection();
    await this.host.add(a, s.end);
  }

  private onKey(e: KeyboardEvent) {
    if (e.target instanceof HTMLInputElement) return;
    if (e.key === "Escape") { this.measure = null; this.cancel(); this.select(this.selection); this.host.say(""); }
    if ((e.key === "Delete" || e.key === "Backspace") && this.selection) {
      const id = this.selection;
      this.select(null);
      this.host.remove(id);
    }
  }

  private preview(a: THREE.Vector3, b: THREE.Vector3, text: string) {
    this.host.view.clearMarks();
    const line = new THREE.Line(new THREE.BufferGeometry().setFromPoints([a, b]),
      new THREE.LineDashedMaterial({ color: INK, dashSize: 60, gapSize: 40, depthTest: false, transparent: true }));
    line.computeLineDistances();
    this.host.view.marks.add(withOrder(line));
    this.mark(b);
    this.host.say(text);
  }

  private mark(p: THREE.Vector3) {
    this.host.view.marks.add(points([p], 0xffffff, 11), points([p], INK, 8));
  }

  /** The measurement: its first node marked, then a dimension line between the two with the distance on it. */
  private showMeasure() {
    const view = this.host.view, m = this.measure!;
    view.clearMarks();
    const a = this.node(m.a)!, b = m.b ? this.node(m.b)! : null;
    this.host.measured(a, b);
    if (!b) {
      this.mark(v3(a.point));
      return this.host.say(`From ${a.name}: click the second node.`);
    }
    const pa = v3(a.point), pb = v3(b.point);
    const line = new THREE.Line(new THREE.BufferGeometry().setFromPoints([pa, pb]),
      new THREE.LineDashedMaterial({ color: 0x9a3412, dashSize: 60, gapSize: 30, depthTest: false, transparent: true }));
    line.computeLineDistances();
    view.marks.add(withOrder(line));
    this.mark(pa);
    this.mark(pb);
    const tag = label(`${round(pa.distanceTo(pb))}`, pa.clone().lerp(pb, 0.5), DIM, 14);
    tag.center.set(0.5, -0.3);
    view.marks.add(tag);
    this.host.say(`${a.name} to ${b.name}. Type a distance in the panel to move ${b.name}, or click two more nodes.`);
  }

  /** The selected timber's length, its end nodes as handles, and for a brace its set-out: drop, run and angle. */
  private showSelection() {
    const view = this.host.view;
    view.clearMarks();
    const m = this.selection ? this.member(this.selection) : undefined;
    if (!m) return;
    const a = v3(m.start), b = v3(m.end);
    view.marks.add(label(`${Math.round(m.length)}`, a.clone().lerp(b, 0.5), "#1d3f8f", 13));
    if (this.facing(a, b)) view.marks.add(points([a, b], INK, 14), points([a, b], 0xffffff, 8));
    if (m.pitch) {  // the pitch triangle: run along the level from the lower end, rise up to the higher
      const [lo, hi] = a.z <= b.z ? [a, b] : [b, a];
      const foot = new THREE.Vector3(hi.x, hi.y, lo.z);
      for (const [p, q, text, centre] of [[lo, foot, `run ${round(m.pitch.run)}`, [0.5, 1.4]], [foot, hi, `rise ${round(m.pitch.rise)}`, [-0.1, 0.5]]] as const) {
        view.marks.add(withOrder(new THREE.Line(new THREE.BufferGeometry().setFromPoints([p, q]),
          new THREE.LineBasicMaterial({ color: 0x9a3412, depthTest: false, transparent: true }))));
        const tag = label(text, p.clone().lerp(q, 0.5), DIM, 13);
        tag.center.set(centre[0], centre[1]);
        view.marks.add(tag);
      }
      const tag = label(`${round(m.pitch.pitch)}°`, lo, DIM, 13);
      tag.center.set(-0.3, 1.3);
      view.marks.add(tag);
      return;
    }
    const so = m.brace && this.setout(m);
    if (!so) return;
    // label anchors (sprite centre): drop left of the post, run above the beam, angle under the beam beside the run node,
    // so none sits on the brace's own length label or a node name
    const dims = [[so.drop, `drop ${round(m.brace!.drop)}`, [1.15, 0.5]], [so.run, `run ${round(m.brace!.run)}`, [0.5, -0.5]]] as const;
    for (const [n, text, centre] of dims) {
      view.marks.add(withOrder(new THREE.Line(new THREE.BufferGeometry().setFromPoints([so.corner, n]),
        new THREE.LineBasicMaterial({ color: 0x9a3412, depthTest: false, transparent: true }))));
      const tag = label(text, so.corner.clone().lerp(n, 0.5), DIM, 13);
      tag.center.set(centre[0], centre[1]);
      view.marks.add(tag);
    }
    const tag = label(`${round(m.brace!.angle)}°`, so.run, DIM, 13);
    tag.center.set(-0.25, 1.6);
    view.marks.add(tag);
  }

  /** A brace's corner, drop node and run node in the world, by the backend's rule (`Document.setout`): both nodes are
   * measured from the same corner, and the drop node is the one in the steeper direction from it. */
  private setout(m: Member): { corner: THREE.Vector3; drop: THREE.Vector3; run: THREE.Vector3 } | null {
    const na = this.node(m.a), nb = this.node(m.b);
    const corner = na?.origin && na.origin === nb?.origin ? this.node(na.origin) : undefined;
    if (!na || !nb || !corner) return null;
    const c = v3(corner.point), pa = v3(na.point), pb = v3(nb.point);
    const steep = (p: THREE.Vector3) => Math.abs(p.clone().sub(c).normalize().z);
    const [drop, run] = steep(pa) >= steep(pb) ? [pa, pb] : [pb, pa];
    return { corner: c, drop, run };
  }
}

const round = (x: number) => Math.round(x * 10) / 10;

function points(ps: THREE.Vector3[], color: number, size: number): THREE.Points {
  return withOrder(new THREE.Points(new THREE.BufferGeometry().setFromPoints(ps),
    new THREE.PointsMaterial({ color, size, sizeAttenuation: false, depthTest: false, transparent: true })));
}

/** Marks draw after everything else, labels included, so a handle is never hidden. */
function withOrder<T extends THREE.Object3D>(o: T): T {
  o.renderOrder = 999;
  return o;
}

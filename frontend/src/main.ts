import * as THREE from "three";
import { addEdge, changeEdge, deleteEdge, fetchScene, moveNode, setBrace, setPitch, straighten, type Lock, type PitchLock, type Member, type Node, type Vec3, type Scene } from "./api/scene";
import { Editor, type Tool } from "./modes/frame/editor";
import { View } from "./scene/view";

const nav = document.getElementById("views")!;
const tools = document.getElementById("tools")!;
const status = document.getElementById("status")!;
const panel = document.getElementById("panel")!;
const view = new View(document.body);
let current: Scene = { members: [], nodes: [], frames: [], export_error: null };

function el(parent: HTMLElement, label: string, onclick: () => void, title = "") {
  const b = document.createElement("button");
  b.textContent = label;
  b.title = title;
  b.onclick = onclick;
  parent.appendChild(b);
  return b;
}

function press(group: Iterable<Element>, on: Element | null) {
  for (const o of group) o.setAttribute("aria-pressed", String(o === on));
}

function problems(s: Scene): string {
  const failed = s.members.filter((m) => m.failures.length);
  const parts = [];
  if (failed.length) parts.push(`Not jointed correctly (red): ${failed.map((m) => `${m.name}: ${m.failures[0]}`).join("; ")}`);
  if (s.export_error) parts.push(`No machine file: ${s.export_error}`);
  return parts.join(" · ");
}

function show(s: Scene) {
  current = s;
  view.setMembers(s.members);
  view.setWire(s.members, s.nodes);
  editor.refresh();
  say("");
}

function say(text: string) {
  status.textContent = [text, problems(current)].filter(Boolean).join(" · ");
}

async function attempt(work: () => Promise<Scene>) {
  try {
    show(await work());
  } catch (e) {
    say(`Not done: ${(e as Error).message}`);
    editor.refresh(); // put the typed boxes back to what the frame really is
  }
}

// ---- the selection panel: only a selected timber shows its type, size and set-out ----

/** A typed number box; `commit` runs on Enter or leaving the box, only if the value changed. */
function numberBox(parent: HTMLElement, value: number, name: string, commit: (v: number) => void) {
  const i = document.createElement("input");
  i.type = "number";
  i.value = String(Math.round(value * 10) / 10);
  i.setAttribute("aria-label", name);
  // save on leaving the box or Enter only: `change` also fires on every spinner click and wheel tick
  i.onblur = () => { const v = i.valueAsNumber; if (Number.isFinite(v) && v !== value) commit(v); };
  i.onkeydown = (e) => { if (e.key === "Enter") i.blur(); };
  parent.appendChild(i);
  return i;
}

function row(text = "") {
  const r = document.createElement("div");
  r.className = "row";
  if (text) r.append(text);
  panel.appendChild(r);
  return r;
}

function fillPanel(m: Member | undefined) {
  // the panel is rebuilt after every save: keep the box the carpenter tabbed into
  const focused = (document.activeElement as HTMLElement | null)?.getAttribute("aria-label");
  panel.replaceChildren();
  panel.hidden = !m;
  if (!m) return;
  const h = document.createElement("h2");
  h.textContent = `${m.name} · ${m.type} · oak`; // the type follows the shape: plumb post, level beam, triangle brace
  panel.appendChild(h);
  if (m.straighten.length) {
    const s = row();
    for (const axis of m.straighten)
      el(s, `Straighten ${axis}`, () => attempt(() => straighten(m.id, axis)), "The end fewer timbers meet at moves");
  }
  const size = row();
  numberBox(size, m.depth, "depth, mm", (v) => attempt(() => changeEdge(m.id, { depth: v })));
  size.append(" × ");
  numberBox(size, m.thickness, "thickness, mm", (v) => attempt(() => changeEdge(m.id, { thickness: v })));
  size.append(" mm");
  row("depth × thickness").className = "note";
  const cut = row();
  cut.append(Object.assign(document.createElement("span"), { textContent: "cut", className: "key" }));
  cut.append(`${Math.round(m.cut_length)} mm, end of joint to end of joint`);
  const len = row();
  len.append(Object.assign(document.createElement("span"), { textContent: "length", className: "key" }));
  if (m.brace) len.append(`${Math.round(m.length)} mm c–c`); // a set-out brace's length follows drop, run and angle
  else {
    numberBox(len, m.length, "length, mm c–c", (v) => attempt(() => changeEdge(m.id, { length: v })));
    len.append(" mm c–c");
  }
  // a set-out: three boxes, one padlock; typing one moves the third
  const setout = <K extends string>(lock: K, fields: [K, number, string][], set: (c: Record<string, number | K>) => Promise<Scene>) => {
    for (const [key, value, unit] of fields) {
      const r = row();
      r.append(Object.assign(document.createElement("span"), { textContent: key, className: "key" }));
      numberBox(r, value, `${key}, ${unit}`, (v) => attempt(() => set({ [key]: v })));
      const b = el(r, lock === key ? "🔒" : "🔓", () => attempt(() => set({ lock: key })), `Hold the ${key} when another value is typed`);
      b.className = "lock";
      b.setAttribute("aria-pressed", String(lock === key));
      b.setAttribute("aria-label", `lock ${key}`);
    }
  };
  if (m.brace) setout<Lock>(m.brace.lock, [["drop", m.brace.drop, "mm down the post from the corner"],
    ["run", m.brace.run, "mm along the beam from the corner"], ["angle", m.brace.angle, "° from the beam"]], (c) => setBrace(m.id, c));
  if (m.pitch) setout<PitchLock>(m.pitch.lock, [["pitch", m.pitch.pitch, "° from level"],
    ["run", m.pitch.run, "mm in plan"], ["rise", m.pitch.rise, "mm up"]], (c) => setPitch(m.id, c));

  if (focused) panel.querySelector<HTMLInputElement>(`input[aria-label="${focused}"]`)?.focus();
  el(row(), "Delete", () => { editor.select(null); attempt(() => deleteEdge(m.id)); }, "Delete this timber (or press Delete)");
}

/** The panel for a measurement: the distance between two nodes, typed over to move the second node along the line. */
function fillMeasure(a: Node | null, b: Node | null) {
  panel.replaceChildren();
  panel.hidden = !a;
  if (!a) return;
  const h = document.createElement("h2");
  h.textContent = b ? `Measure ${a.name} → ${b.name}` : `Measure from ${a.name}`;
  panel.appendChild(h);
  if (!b) return void row("Click the second node.").classList.add("note");
  const d = b.point.map((c, i) => c - a.point[i]);
  const dist = Math.hypot(...d);
  const r = row();
  numberBox(r, dist, "distance, mm", (v) => {
    const to = a.point.map((c, i) => c + (d[i] / dist) * v) as Vec3;
    attempt(() => moveNode(b.id, to));
  });
  r.append(" mm c–c");
  row(`across ${Math.round(d[0])} · along ${Math.round(d[1])} · up ${Math.round(d[2])}`).className = "note";
  const deg = (r: number) => Math.round(r * 1800 / Math.PI) / 10;
  row(`pitch ${deg(Math.atan2(Math.abs(d[2]), Math.hypot(d[0], d[1])))}° · bearing ${deg(Math.atan2(d[1], d[0]))}° in plan`).className = "note";
}

const editor = new Editor({
  view,
  scene: () => current,
  add: (a, b) => attempt(() => addEdge(a, b)),
  move: (id, p) => attempt(() => moveNode(id, p)),
  remove: (id) => attempt(() => deleteEdge(id)),
  say,
  selected: (id) => fillPanel(current.members.find((x) => x.id === id)),
  measured: fillMeasure,
});

function setTool(t: Tool, b: HTMLElement) {
  press(toolButtons, b);
  editor.setTool(t);
}
const toolButtons = [
  el(tools, "Select", () => setTool("select", toolButtons[0]), "Click a timber; drag nodes in a flat view"),
  el(tools, "Draw timber", () => setTool("draw", toolButtons[1]), "In a flat view (Front, Top, …): click the start, then the end; nodes and timbers snap"),
  el(tools, "Measure", () => setTool("measure", toolButtons[2]), "Click two nodes: see the distance, type one to move the second node"),
];
// pictorial tool buttons: an arrow pointer, a pencil, a ruler; each keeps its name for screen readers
const ICONS = [
  ["Select", `<path d="M5 2 L5 16 L8.5 12.5 L11 18 L13 17 L10.5 11.5 L15 11.5 Z" fill="#fffdf8"/>`],
  ["Draw timber", `<path d="M4 16 L14 6 L16.5 8.5 L6.5 18.5 L3 19.5 Z" fill="#e8c27a"/><path d="M14 6 L15.5 4.5 L18 7 L16.5 8.5" fill="#d98b8b"/><path d="M4 16 L3 19.5 L6.5 18.5" fill="currentColor"/>`],
  ["Measure", `<g transform="rotate(-40 10 10)"><rect x="0.5" y="6.5" width="19" height="7" rx="0.8" fill="#e8c27a"/><path d="M3 6.5 L3 10.5 M5 6.5 L5 8.7 M7 6.5 L7 8.7 M9 6.5 L9 10.5 M11 6.5 L11 8.7 M13 6.5 L13 8.7 M15 6.5 L15 10.5 M17 6.5 L17 8.7" stroke-width="0.9"/></g>`],
];
ICONS.forEach(([name, svg], i) => {
  const b = toolButtons[i];
  b.innerHTML = `<svg width="22" height="22" viewBox="0 0 20 20" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.2" stroke-linejoin="round">${svg}</svg>`;
  b.ariaLabel = name;
  b.classList.add("icon");
});
press(toolButtons, toolButtons[0]);

// The six standard drawing views, as in a CAD orientation panel: each is a plane, seen square on, with its x and y
// axes on screen. Its depth starts at the origin and moves to whatever node or timber is clicked first (editor setDepth).
const Z: Vec3 = [0, 0, 1];
const STANDARD: [string, Vec3, Vec3, string][] = [
  ["Front", [1, 0, 0], Z, "front"], ["Back", [-1, 0, 0], Z, "back"],
  ["Left", [0, -1, 0], Z, "left"], ["Right", [0, 1, 0], Z, "right"],
  ["Top", [1, 0, 0], [0, 1, 0], "top"], ["Bottom", [1, 0, 0], [0, -1, 0], "bottom"],
];

// a wire cube with the viewed face shaded (20 px box: front square, back square up and right)
const FACES: Record<string, string> = {
  front: "2,7 13,7 13,18 2,18", back: "7,2 18,2 18,13 7,13", top: "2,7 13,7 18,2 7,2",
  bottom: "2,18 13,18 18,13 7,13", left: "2,7 7,2 7,13 2,18", right: "13,7 18,2 18,13 13,18",
};
function cubeIcon(face: string): string {
  const edges = Object.values(FACES).map((f) => `<polygon points="${f}"/>`).join("");
  return `<svg width="22" height="22" viewBox="0 0 20 20" aria-hidden="true"><g fill="none" stroke="currentColor" stroke-width="1">${edges}</g>`
    + `<polygon points="${FACES[face]}" fill="#4a90d9" fill-opacity="0.75" stroke="currentColor"/></svg>`;
}

function viewButton(label: string, open: () => void, icon = "") {
  const b = el(nav, icon ? "" : label, () => {
    press(nav.querySelectorAll("[data-view]"), b);
    open();
    editor.setTool(editor.tool);
    editor.refresh();
  });
  b.dataset.view = "";
  if (icon) { b.innerHTML = icon; b.title = b.ariaLabel = `${label} view`; b.className = "icon"; }
  return b;
}

fetchScene().then((s) => {
  show(s);
  for (const [name, xaxis, yaxis, face] of STANDARD)
    viewButton(name, () => view.elevation({ name, origin: [0, 0, 0], xaxis, yaxis }), cubeIcon(face));
  // pictorial: a small shaded cube with an orbit arrow round it, so it reads as "turn the view", not another face
  const pictorial = `<svg width="22" height="22" viewBox="0 0 20 20" aria-hidden="true" stroke="currentColor" stroke-width="1">`
    + `<g transform="translate(3.3 1.5) scale(0.67)"><polygon points="${FACES.front}" fill="#4a90d9" fill-opacity="0.75"/>`
    + `<polygon points="${FACES.top}" fill="#4a90d9" fill-opacity="0.35"/><polygon points="${FACES.right}" fill="#2f6aa8" fill-opacity="0.9"/></g>`
    + `<path d="M2 13 A8 3.6 0 0 0 18 13" fill="none" stroke-width="1.4"/><path d="M15.6 13.4 L18 13 L18.6 10.7" fill="none" stroke-width="1.4" stroke-linejoin="round"/></svg>`;
  const iso = viewButton("3D", () => view.perspective(), pictorial);
  iso.title = "3D view: drag to turn, wheel to zoom";
  iso.style.marginLeft = "12px";
  iso.click();
  const rs = el(nav, "Reference sides", () => {
    const on = rs.getAttribute("aria-pressed") !== "true";
    rs.setAttribute("aria-pressed", String(on));
    view.showOverlay(on);
  });
  rs.setAttribute("aria-pressed", "false");
  rs.style.marginLeft = "18px";
}).catch((e) => { status.textContent = `Could not load the frame: ${e.message}`; });

// dev only: lets the screenshot scripts find a world point on screen; not in the production build
if (import.meta.env.DEV) (window as any).oak = { screen: (p: [number, number, number]) => view.toScreen(new THREE.Vector3(...p)) };

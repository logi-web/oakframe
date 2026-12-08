import * as THREE from "three";
import { addEdge, changeEdge, deleteEdge, fetchScene, moveNode, setBrace, type Lock, type Member, type Node, type Vec3, type Scene, type TimberType } from "./api/scene";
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
  h.textContent = `${m.name} · oak`;
  panel.appendChild(h);
  const types = row();
  const typeButtons = (["post", "beam", "brace"] as TimberType[]).map((t) =>
    el(types, t, () => attempt(() => changeEdge(m.id, { type: t })), `Make this timber a ${t}`));
  press(typeButtons, typeButtons[["post", "beam", "brace"].indexOf(m.type)]);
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
  if (m.brace) {
    const b = m.brace;
    const fields: [Lock, string, number, string][] = [
      ["drop", "drop", b.drop, "mm down the post from the corner"],
      ["run", "run", b.run, "mm along the beam from the corner"],
      ["angle", "angle", b.angle, "° from the beam"],
    ];
    for (const [key, text, value, unit] of fields) {
      const r = row();
      r.append(Object.assign(document.createElement("span"), { textContent: text, className: "key" }));
      numberBox(r, value, `${text}, ${unit}`, (v) => attempt(() => setBrace(m.id, { [key]: v })));
      const lock = el(r, b.lock === key ? "🔒" : "🔓", () => attempt(() => setBrace(m.id, { lock: key })),
        `Hold the ${text} when another value is typed`);
      lock.className = "lock";
      lock.setAttribute("aria-pressed", String(b.lock === key));
      lock.setAttribute("aria-label", `lock ${text}`);
    }
    row(`Type one value: the locked one stays, the other follows.`).className = "note";
  }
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
  row(`Type a distance: ${b.name} moves along the line. Posts stay plumb and beams level, so timbers joined to it follow.`).className = "note";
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
  const iso = viewButton("3D", () => view.perspective());
  iso.title = "3D view: drag to turn, wheel to zoom";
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

import * as THREE from "three";
import { addEdge, changeEdge, deleteEdge, fetchScene, moveNode, setBrace, type Lock, type Member, type Scene, type TimberType } from "./api/scene";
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
  i.onchange = () => { const v = i.valueAsNumber; if (Number.isFinite(v) && v !== value) commit(v); };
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
  row(`depth × thickness, ${Math.round(m.length)} mm long c–c`).className = "note";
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
  el(row(), "Delete", () => { editor.select(null); attempt(() => deleteEdge(m.id)); }, "Delete this timber (or press Delete)");
}

const editor = new Editor({
  view,
  scene: () => current,
  add: (a, b) => attempt(() => addEdge(a, b)),
  move: (id, p) => attempt(() => moveNode(id, p)),
  remove: (id) => attempt(() => deleteEdge(id)),
  say,
  selected: (id) => fillPanel(current.members.find((x) => x.id === id)),
});

function setTool(t: Tool, b: HTMLElement) {
  press(toolButtons, b);
  editor.setTool(t);
}
const toolButtons = [
  el(tools, "Select", () => setTool("select", toolButtons[0]), "Click a timber; drag nodes in a wall view"),
  el(tools, "Draw timber", () => setTool("draw", toolButtons[1]), "In a wall view: click the start, then the end; nodes and timbers snap"),
];
press(toolButtons, toolButtons[0]);

function viewButton(label: string, open: () => void) {
  const b = el(nav, label, () => {
    press(nav.querySelectorAll("[data-view]"), b);
    open();
    editor.setTool(editor.tool);
    editor.refresh();
  });
  b.dataset.view = "";
  return b;
}

fetchScene().then((s) => {
  show(s);
  viewButton("3D", () => view.perspective()).click();
  for (const f of s.frames) viewButton(f.name, () => view.elevation(f));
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

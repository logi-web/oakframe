import * as THREE from "three";
import { addMember, changeMember, deleteMember, fetchScene, type Scene } from "./api/scene";
import { Editor, type Tool } from "./modes/frame/editor";
import { View } from "./scene/view";

// Sections a carpenter picks from: depth in the wall x thickness, mm (C81: compas height = depth, width = thickness).
// shortcut: a fixed list until stock comes from the library
const SECTIONS: [number, number][] = [[200, 200], [200, 150], [150, 150], [150, 100], [100, 100]];

const nav = document.getElementById("views")!;
const tools = document.getElementById("tools")!;
const status = document.getElementById("status")!;
const view = new View(document.body);
let current: Scene = { members: [], frames: [], export_error: null };
let section: [number, number] = SECTIONS[0];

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
  }
}

const editor = new Editor({
  view,
  scene: () => current,
  add: (start, end) => attempt(() => addMember({ start, end, width: section[1], height: section[0] })),
  change: (id, c) => attempt(() => changeMember(id, c)),
  remove: (id) => attempt(() => deleteMember(id)),
  say,
  selected: (id) => {
    const m = current.members.find((x) => x.id === id);
    if (m) section = [m.height, m.width];
    press(sectionButtons, sectionButtons.find((b) => b.dataset.size === section.join("x")) ?? null);
    deleteButton.disabled = !m;
    if (m) say(`${m.name}: ${m.height} × ${m.width}, ${Math.round(Math.hypot(...m.end.map((c, i) => c - m.start[i])))} mm long.`);
  },
});

function setTool(t: Tool, b: HTMLElement) {
  press(toolButtons, b);
  editor.setTool(t);
}
const toolButtons = [
  el(tools, "Select", () => setTool("select", toolButtons[0]), "Click a timber; drag its ends in a wall view"),
  el(tools, "Draw timber", () => setTool("draw", toolButtons[1]), "In a wall view: click the start, then the end"),
];
press(toolButtons, toolButtons[0]);
const sectionButtons = SECTIONS.map(([depth, thick]) => {
  const b = el(tools, `${depth} × ${thick}`, () => {
    section = [depth, thick];
    press(sectionButtons, b);
    if (editor.selection) attempt(() => changeMember(editor.selection!, { width: thick, height: depth }));
  }, "Section, depth in the wall × thickness, mm: sets the selected timber and the next one drawn");
  b.dataset.size = `${depth}x${thick}`;
  return b;
});
sectionButtons[0].style.marginLeft = "18px";
press(sectionButtons, sectionButtons[0]);
const deleteButton = el(tools, "Delete", () => {
  const id = editor.selection;
  if (!id) return;
  editor.select(null);
  attempt(() => deleteMember(id));
}, "Delete the selected timber (or press Delete)");
deleteButton.style.marginLeft = "18px";
deleteButton.disabled = true;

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

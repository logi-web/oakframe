import { fetchScene } from "./api/scene";
import { View } from "./scene/view";

const nav = document.getElementById("views")!;
const status = document.getElementById("status")!;
const view = new View(document.body);

function button(label: string, show: () => void) {
  const b = document.createElement("button");
  b.textContent = label;
  b.onclick = () => {
    for (const o of nav.children) o.setAttribute("aria-pressed", String(o === b));
    show();
  };
  nav.appendChild(b);
  return b;
}

fetchScene().then((s) => {
  view.setMembers(s.members);
  const failed = s.members.filter((m) => m.failures.length);
  if (failed.length) status.textContent = `Not cut correctly (shown red): ${failed.map((m) => m.name).join(", ")}`;
  button("3D", () => view.perspective()).click();
  for (const f of s.frames) button(f.name, () => view.elevation(f));
}).catch((e) => { status.textContent = `Could not load the frame: ${e.message}`; });

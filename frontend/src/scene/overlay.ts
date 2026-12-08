import * as THREE from "three";
import type { Member, Side, Vec3 } from "../api/scene";

const INK = "#1d3f8f"; // BTLx side labels in blue, so they never read as the timber's own markings

/** A label lying flat on the face, readable from outside it. On a long face it is a strip along the timber. */
function sideLabel(s: Side, xaxis: Vec3, length: number): THREE.Mesh {
  const n = new THREE.Vector3(...s.normal);
  let u = new THREE.Vector3(...xaxis); // text runs along the timber where it can
  const along = Math.abs(u.dot(n)) < 0.5; // RS1-4: the face runs the timber's length
  if (!along) u = new THREE.Vector3(0, 0, 1).cross(n);
  if (u.lengthSq() < 1e-6) u = new THREE.Vector3(1, 0, 0);
  u.addScaledVector(n, -u.dot(n)).normalize();
  const v = new THREE.Vector3().crossVectors(n, u);

  const h = s.span * 0.8;
  const w = along ? Math.min(length * 0.6, h * 4) : h;
  const lines = [`RS${s.rs}`, ...s.processings];
  const canvas = document.createElement("canvas");
  canvas.height = 256;
  canvas.width = Math.round(256 * w / h);
  const g = canvas.getContext("2d")!;
  g.fillStyle = "rgba(255,255,255,0.88)";
  g.fillRect(6, 6, canvas.width - 12, 244);
  g.strokeStyle = g.fillStyle = INK;
  g.lineWidth = 6;
  g.strokeRect(6, 6, canvas.width - 12, 244);
  g.textBaseline = "middle";
  if (along) { // "RS3" large on the left, the cuts on this side listed to its right
    g.font = "bold 150px system-ui, sans-serif";
    g.fillText(`RS${s.rs}`, 30, 132);
    const fit = Math.min(64, 220 / Math.max(1, s.processings.length));
    g.font = `${fit}px system-ui, sans-serif`;
    s.processings.forEach((p, i) => g.fillText(p, 340, 128 + (i - (s.processings.length - 1) / 2) * fit * 1.1, canvas.width - 370));
  } else {
    g.textAlign = "center";
    const size = lines.length > 2 ? 52 : 80;
    lines.forEach((t, i) => {
      g.font = `${i ? "" : "bold "}${i ? size * 0.7 : size}px system-ui, sans-serif`;
      g.fillText(t, 128, 128 + (i - (lines.length - 1) / 2) * size, 236);
    });
  }
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 8; // labels are mostly seen at a slant
  const mesh = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ map: tex, transparent: true }));
  mesh.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(u, v, n));
  mesh.position.set(...s.centre).addScaledVector(n, 1); // 1 mm proud of the face, so it isn't hidden by it
  return mesh;
}

/** Reference sides of every part, and an arrow from each part's zero point along its X (StartX runs this way). */
export function overlayObject(members: Member[]): THREE.Group {
  const group = new THREE.Group();
  for (const m of members) {
    const o = m.overlay;
    if (!o) continue; // no export, so nothing to show: the status line says why
    for (const s of o.sides) group.add(sideLabel(s, o.xaxis, o.length));
    group.add(new THREE.ArrowHelper(new THREE.Vector3(...o.xaxis), new THREE.Vector3(...o.origin),
      Math.min(600, o.length / 3), INK, 80, 50));
  }
  return group;
}

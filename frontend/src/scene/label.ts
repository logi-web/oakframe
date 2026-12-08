import * as THREE from "three";

/** A text tag that stays the same size on screen and is never hidden by timber. View.fitLabels sizes it each frame
 * (three's sizeAttenuation:false doesn't apply to orthographic cameras, and the elevations are orthographic). */
export function label(text: string, at: THREE.Vector3, color = "#1d3f8f", px = 15): THREE.Sprite {
  const canvas = document.createElement("canvas");
  const g = canvas.getContext("2d")!;
  const font = `600 ${px * 2}px system-ui, sans-serif`;
  g.font = font;
  canvas.width = Math.ceil(g.measureText(text).width) + 16;
  canvas.height = px * 2 + 12;
  g.font = font;
  g.fillStyle = "rgba(255,253,248,0.9)";
  g.fillRect(0, 0, canvas.width, canvas.height);
  g.fillStyle = color;
  g.textBaseline = "middle";
  g.fillText(text, 8, canvas.height / 2);
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex, depthTest: false, transparent: true }));
  s.userData.px = [canvas.width / 2, canvas.height / 2]; // on-screen size in CSS pixels
  s.position.copy(at);
  s.renderOrder = 1000;
  return s;
}

/** Scale every label under `root` so it is `userData.px` CSS pixels on screen. */
export function fitLabels(root: THREE.Object3D, cam: THREE.PerspectiveCamera | THREE.OrthographicCamera, heightPx: number) {
  root.traverse((o) => {
    const px = o.userData.px as [number, number] | undefined;
    if (!px || !(o instanceof THREE.Sprite)) return;
    const perPx = cam instanceof THREE.OrthographicCamera
      ? (cam.top - cam.bottom) / cam.zoom / heightPx
      : 2 * Math.tan(THREE.MathUtils.degToRad(cam.fov / 2)) * -o.getWorldPosition(new THREE.Vector3()).applyMatrix4(cam.matrixWorldInverse).z / heightPx;
    o.scale.set(px[0] * perPx, px[1] * perPx, 1);
  });
}

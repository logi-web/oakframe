import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import type { Frame, Member } from "../api/scene";
import { overlayObject } from "./overlay";

THREE.Object3D.DEFAULT_UP.set(0, 0, 1); // model space is Z-up, mm

const OAK = 0xc8a46e;
const FAILED = 0xc0392b; // a cut compas could not make is missing from the drawn solid (C40)

function memberObject(m: Member): THREE.Group {
  const g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.Float32BufferAttribute(m.positions, 3));
  g.setIndex(m.triangles);
  g.computeVertexNormals();
  const solid = new THREE.Mesh(g, new THREE.MeshStandardMaterial({
    color: m.failures.length ? FAILED : OAK, roughness: 0.85, flatShading: true, polygonOffset: true, polygonOffsetFactor: 1, polygonOffsetUnits: 1,
  }));
  const seg: number[] = [];
  for (const e of m.edges) for (let i = 0; i + 5 < e.length; i += 3) seg.push(...e.slice(i, i + 6));
  const lines = new THREE.BufferGeometry();
  lines.setAttribute("position", new THREE.Float32BufferAttribute(seg, 3));
  const group = new THREE.Group();
  group.name = m.name;
  group.add(solid, new THREE.LineSegments(lines, new THREE.LineBasicMaterial({ color: 0x2a2116 })));
  return group;
}

export class View {
  readonly renderer = new THREE.WebGLRenderer({ antialias: true });
  readonly scene = new THREE.Scene();
  private camera: THREE.Camera;
  private controls: OrbitControls;
  private box = new THREE.Box3();
  private overlay = new THREE.Group();

  constructor(container: HTMLElement) {
    this.renderer.setPixelRatio(window.devicePixelRatio);
    container.appendChild(this.renderer.domElement);
    this.scene.background = new THREE.Color(0xf4f1ea);
    this.scene.add(new THREE.HemisphereLight(0xffffff, 0x8a7a5c, 1.6));
    const sun = new THREE.DirectionalLight(0xffffff, 1.4);
    sun.position.set(-3, -5, 8);
    this.scene.add(sun);
    this.camera = new THREE.PerspectiveCamera();
    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    window.addEventListener("resize", () => this.resize());
    this.renderer.setAnimationLoop(() => this.renderer.render(this.scene, this.camera));
  }

  setMembers(members: Member[]) {
    for (const m of members) this.scene.add(memberObject(m));
    this.box.setFromObject(this.scene);
    this.overlay = overlayObject(members);
    this.overlay.visible = false;
    this.scene.add(this.overlay);
    const size = this.box.getSize(new THREE.Vector3());
    const grid = new THREE.GridHelper(Math.ceil(Math.max(size.x, size.y) * 2 / 1000) * 1000, 20, 0xb5a789, 0xd8cfbb);
    grid.rotation.x = Math.PI / 2; // GridHelper lies in XZ; the framing floor is XY
    this.scene.add(grid);
  }

  /** Show or hide the BTLx reference sides. */
  showOverlay(on: boolean) {
    this.overlay.visible = on;
  }

  /** Orbit view of the whole frame. */
  perspective() {
    const c = this.box.getCenter(new THREE.Vector3());
    const r = this.box.getBoundingSphere(new THREE.Sphere()).radius;
    const cam = new THREE.PerspectiveCamera(40, 1, r / 100, r * 20);
    cam.position.copy(c).add(new THREE.Vector3(-1.6, -2.2, 1.2).multiplyScalar(r));
    this.use(cam, c, true);
  }

  /** True-shape elevation of a wall or bent, square to its plane, seen from its normal side. */
  elevation(f: Frame) {
    const x = new THREE.Vector3(...f.xaxis).normalize();
    const y = new THREE.Vector3(...f.yaxis).normalize();
    const n = new THREE.Vector3().crossVectors(x, y);
    const c = this.box.getCenter(new THREE.Vector3());
    const r = this.box.getBoundingSphere(new THREE.Sphere()).radius;
    const cam = new THREE.OrthographicCamera(-r, r, r, -r, 0, r * 4);
    cam.up.copy(y);
    cam.position.copy(c).addScaledVector(n, r * 2);
    this.use(cam, c, false);
  }

  private use(cam: THREE.PerspectiveCamera | THREE.OrthographicCamera, target: THREE.Vector3, rotate: boolean) {
    this.controls.dispose();
    this.camera = cam;
    this.controls = new OrbitControls(cam, this.renderer.domElement);
    this.controls.target.copy(target);
    this.controls.enableRotate = rotate; // an elevation that turns is no longer an elevation
    this.controls.screenSpacePanning = true;
    this.controls.zoomToCursor = true; // zoom into the joint under the pointer
    cam.lookAt(target);
    this.resize();
  }

  private resize() {
    const w = window.innerWidth, h = window.innerHeight, a = w / h;
    this.renderer.setSize(w, h);
    const cam = this.camera;
    if (cam instanceof THREE.PerspectiveCamera) cam.aspect = a;
    if (cam instanceof THREE.OrthographicCamera) {
      const half = (cam.top - cam.bottom) / 2;
      cam.left = -half * a; cam.right = half * a;
    }
    (cam as THREE.PerspectiveCamera | THREE.OrthographicCamera).updateProjectionMatrix();
    this.controls.update();
  }
}

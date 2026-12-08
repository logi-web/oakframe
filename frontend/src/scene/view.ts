import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import type { Frame, Member, Node } from "../api/scene";
import { fitLabels, label } from "./label";
import { overlayObject } from "./overlay";

THREE.Object3D.DEFAULT_UP.set(0, 0, 1); // model space is Z-up, mm

const OAK = 0xc8a46e;
const FAILED = 0xc0392b; // a cut compas could not make is missing from the drawn solid (C40)
const SELECTED = 0x1d3f8f;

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
  group.userData.id = m.id;
  group.add(solid, new THREE.LineSegments(lines, new THREE.LineBasicMaterial({ color: 0x2a2116 })));
  return group;
}

export class View {
  readonly renderer = new THREE.WebGLRenderer({ antialias: true });
  readonly scene = new THREE.Scene();
  camera: THREE.PerspectiveCamera | THREE.OrthographicCamera;
  controls: OrbitControls;
  /** The wall or bent being viewed square-on, or null in 3D. Drawing happens on its plane. */
  frame: Frame | null = null;
  /** Preview lines, snap marks and end handles: redrawn by the editor, never picked. */
  readonly marks = new THREE.Group();
  private box = new THREE.Box3();
  private members = new THREE.Group();
  private overlay = new THREE.Group();
  private floor = new THREE.Group();
  private wallGrid = new THREE.Group();
  /** The wireframe: centrelines and named nodes, drawn over the timbers. */
  private wire = new THREE.Group();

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
    this.overlay.visible = false; // off until asked for; each rebuild keeps the current setting
    this.marks.renderOrder = 999;
    this.scene.add(this.members, this.overlay, this.floor, this.wallGrid, this.wire, this.marks);
    window.addEventListener("resize", () => this.resize());
    this.renderer.setAnimationLoop(() => {
      fitLabels(this.scene, this.camera, this.renderer.domElement.clientHeight);
      this.renderer.render(this.scene, this.camera);
    });
  }

  /** Replace the wireframe: a thin line on every centreline, a dot and a name on every node. */
  setWire(members: Member[], nodes: Node[]) {
    dispose(this.wire);
    this.wire.clear();
    const pts = members.flatMap((m) => [new THREE.Vector3(...m.start), new THREE.Vector3(...m.end)]);
    const lines = new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(pts),
      new THREE.LineBasicMaterial({ color: 0x3b3020, depthTest: false, transparent: true, opacity: 0.7 }));
    lines.renderOrder = 900;
    const dots = new THREE.Points(new THREE.BufferGeometry().setFromPoints(nodes.map((n) => new THREE.Vector3(...n.point))),
      new THREE.PointsMaterial({ color: 0x3b3020, size: 7, sizeAttenuation: false, depthTest: false, transparent: true }));
    dots.renderOrder = 901;
    this.wire.add(lines, dots);
    for (const n of nodes) {
      const tag = label(n.name, new THREE.Vector3(...n.point), "#3b3020", 11);
      tag.center.set(-0.15, -0.35); // up and right of the dot
      this.wire.add(tag);
    }
  }

  /** Replace the drawn members. The first call also frames the camera and lays the floor grid. */
  setMembers(members: Member[]) {
    const first = this.members.children.length === 0 && this.box.isEmpty();
    dispose(this.members);
    dispose(this.overlay);
    this.members.clear();
    for (const m of members) this.members.add(memberObject(m));
    const visible = this.overlay.visible;
    this.scene.remove(this.overlay);
    this.overlay = overlayObject(members);
    this.overlay.visible = visible;
    this.scene.add(this.overlay);
    if (!first) return;
    this.box.setFromObject(this.members);
    // an empty frame still needs a working camera to draw the first timber in (review finding 2)
    if (this.box.isEmpty()) this.box.set(new THREE.Vector3(-3000, -3000, 0), new THREE.Vector3(3000, 3000, 3000));
    const size = this.box.getSize(new THREE.Vector3());
    const grid = new THREE.GridHelper(Math.ceil(Math.max(size.x, size.y) * 2 / 1000) * 1000, 20, 0xb5a789, 0xd8cfbb);
    grid.rotation.x = Math.PI / 2; // GridHelper lies in XZ; the framing floor is XY
    this.floor.add(grid);
  }

  /** Empty the marks group, freeing what it held. */
  clearMarks() {
    dispose(this.marks);
    this.marks.clear();
  }

  /** Tint one member as selected (null: none). */
  select(id: string | null) {
    for (const g of this.members.children) {
      const solid = g.children[0] as THREE.Mesh<THREE.BufferGeometry, THREE.MeshStandardMaterial>;
      solid.material.emissive.set(g.userData.id === id ? SELECTED : 0x000000);
      solid.material.emissiveIntensity = g.userData.id === id ? 0.6 : 0;
    }
  }

  private ray(e: PointerEvent): THREE.Raycaster {
    const r = this.renderer.domElement.getBoundingClientRect();
    const ndc = new THREE.Vector2(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    const ray = new THREE.Raycaster();
    ray.setFromCamera(ndc, this.camera);
    return ray;
  }

  /** The member under the pointer, by id. */
  pick(e: PointerEvent): string | null {
    const hit = this.ray(e).intersectObjects(this.members.children.map((g) => g.children[0]))[0];
    return hit ? (hit.object.parent!.userData.id as string) : null;
  }

  /** Where the pointer meets the plane of the wall being viewed. */
  planePoint(e: PointerEvent): THREE.Vector3 | null {
    if (!this.frame) return null;
    const n = new THREE.Vector3().crossVectors(new THREE.Vector3(...this.frame.xaxis), new THREE.Vector3(...this.frame.yaxis)).normalize();
    const plane = new THREE.Plane().setFromNormalAndCoplanarPoint(n, new THREE.Vector3(...this.frame.origin));
    return this.ray(e).ray.intersectPlane(plane, new THREE.Vector3());
  }

  /** A world point in CSS pixels on the canvas, for snapping by distance on screen. */
  toScreen(p: THREE.Vector3): THREE.Vector2 {
    const r = this.renderer.domElement.getBoundingClientRect();
    const v = p.clone().project(this.camera);
    return new THREE.Vector2((v.x + 1) / 2 * r.width + r.left, (1 - v.y) / 2 * r.height + r.top);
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
    this.frame = null;
    this.floor.visible = true;
    dispose(this.wallGrid);
    this.wallGrid.clear();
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
    this.frame = f;
    this.floor.visible = false;
    dispose(this.wallGrid);
    this.wallGrid.clear();
    // the framing floor of this wall: 250 mm squares in its plane, drawn faintly behind the timbers
    const size = Math.ceil(r * 3 / 1000) * 1000;
    const grid = new THREE.GridHelper(size, size / 250, 0xcdbf9f, 0xe4dccb);
    grid.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(x, n, y.clone().negate()));
    grid.position.set(...f.origin);
    this.wallGrid.add(grid);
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

/** Free the GPU buffers and label textures of everything under a group before it is rebuilt. */
function dispose(g: THREE.Object3D) {
  g.traverse((o) => {
    const m = o as THREE.Mesh;
    m.geometry?.dispose();
    for (const mat of [m.material ?? []].flat() as THREE.Material[]) {
      (mat as THREE.MeshBasicMaterial).map?.dispose();
      mat.dispose();
    }
  });
}

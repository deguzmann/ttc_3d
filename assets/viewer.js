import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";

const root = document.getElementById("viewport");
const status = document.getElementById("status");
try {
  const scene = new THREE.Scene();
  scene.background = new THREE.Color("#eef2f6");
  const renderer = new THREE.WebGLRenderer({ antialias: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  root.appendChild(renderer.domElement);
  const camera = new THREE.PerspectiveCamera(42, 1, 0.01, 1000);
  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  scene.add(new THREE.HemisphereLight(0xffffff, 0x7d8a9b, 2.1));
  const light = new THREE.DirectionalLight(0xffffff, 2.8);
  light.position.set(4, 8, 5);
  scene.add(light);
  let center = new THREE.Vector3(), radius = 1;
  const fit = (direction) => {
    const halfFov = THREE.MathUtils.degToRad(camera.fov / 2);
    const distance = radius / Math.sin(Math.min(halfFov, Math.atan(Math.tan(halfFov) * camera.aspect))) * 1.12;
    camera.position.copy(center).add(direction.normalize().multiplyScalar(distance));
    camera.near = Math.max(radius / 1000, 0.001);
    camera.far = Math.max(radius * 100, 100);
    camera.updateProjectionMatrix();
    controls.target.copy(center);
    controls.maxDistance = radius * 20;
    controls.minDistance = radius * .1;
    controls.update();
  };
  const resize = () => {
    const w = Math.max(1, root.clientWidth), h = Math.max(1, root.clientHeight);
    renderer.setSize(w, h);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
  };
  new ResizeObserver(resize).observe(root);
  resize();
  const encoded = document.getElementById("glb-data").textContent.trim();
  const binary = atob(encoded);
  const bytes = Uint8Array.from(binary, c => c.charCodeAt(0));
  new GLTFLoader().parse(bytes.buffer, "", gltf => {
    scene.add(gltf.scene);
    const bounds = new THREE.Box3().setFromObject(gltf.scene);
    const sphere = bounds.getBoundingSphere(new THREE.Sphere());
    center.copy(sphere.center);
    radius = Math.max(sphere.radius, .01);
    const grid = new THREE.GridHelper(radius * 5, 24, 0x9daaba, 0xd2dae4);
    grid.position.y = bounds.min.y - .002;
    grid.position.x = center.x; grid.position.z = center.z;
    scene.add(grid);
    fit(new THREE.Vector3(1, .65, 1.5));
    status.textContent = "";
    document.getElementById("iso").onclick = () => fit(new THREE.Vector3(1,.65,1.5));
    document.getElementById("front").onclick = () => fit(new THREE.Vector3(0,0,1));
    document.getElementById("side").onclick = () => fit(new THREE.Vector3(1,0,0));
    document.getElementById("top").onclick = () => fit(new THREE.Vector3(0,1,.001));
  }, err => { status.textContent = "Не удалось загрузить GLB: " + err.message; });
  renderer.setAnimationLoop(() => { controls.update(); renderer.render(scene, camera); });
} catch (err) {
  status.textContent = "3D-просмотр недоступен: " + err.message;
}

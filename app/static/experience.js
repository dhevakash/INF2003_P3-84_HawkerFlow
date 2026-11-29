/** Scroll-linked food illustration. Local Three.js r167; attribution in vendor/. */
const root = document.getElementById("experience");
const stage = document.querySelector(".scene-visual");
const canvas = document.getElementById("food-scene");
const motionButton = document.getElementById("scene-motion");
const turnButton = document.getElementById("scene-turn");
const progressBar = document.getElementById("story-progress-fill");
const media = window.matchMedia("(prefers-reduced-motion: reduce)");
const shortScreen = window.matchMedia("(max-height: 640px)");
const saveData = Boolean(navigator.connection?.saveData);
const compact =
  window.innerWidth < 760 || (navigator.hardwareConcurrency || 8) <= 4;
const clamp = (n, a = 0, b = 1) => Math.max(a, Math.min(b, n));
const ease = (t) => t * t * (3 - 2 * t);
const panels = [...root.querySelectorAll("[data-story-panel]")];
const chapters = [...root.querySelectorAll("[data-chapter]")];
let paused = media.matches || saveData,
  inView = true,
  signedIn = false,
  suspended = false,
  disposed = false;
let raf = 0,
  idle = null,
  building = false,
  failed = false,
  contextLost = false;
let progress = 0,
  visualProgress = 0,
  target = 0,
  turn = 0,
  targetTurn = 0,
  chapter = -1;
let lastTime = null,
  lastPaint = -Infinity,
  scrollDirty = true,
  needsRender = true;
let renderer,
  scene,
  camera,
  resizeObserver,
  meal,
  ingredients,
  chopsticks,
  viewWidth = 1,
  viewHeight = 1;
const frameInterval = 1000 / 30;

function canRun() {
  return (
    inView &&
    !root.hidden &&
    !signedIn &&
    !document.hidden &&
    !suspended &&
    !disposed &&
    !contextLost
  );
}
function stopFrames() {
  cancelAnimationFrame(raf);
  raf = 0;
  lastTime = null;
}
function invalidate() {
  if (!raf && canRun()) raf = requestAnimationFrame(frame);
}
function readScroll() {
  scrollDirty = true;
  invalidate();
}
function setChapter(value) {
  if (chapter === value) return;
  chapter = value;
  panels.forEach((panel, index) => {
    panel.hidden = index !== value;
  });
  chapters.forEach((button, index) => {
    if (index === value) button.setAttribute("aria-current", "step");
    else button.removeAttribute("aria-current");
  });
  root.dataset.chapter = String(value);
}
function updateMotionButton() {
  motionButton.textContent =
    !renderer && paused
      ? "Enable 3D"
      : paused
        ? "Enable motion"
        : "Pause motion";
  motionButton.setAttribute("aria-pressed", String(paused));
}
function fallback() {
  failed = true;
  building = false;
  contextLost = false;
  root.dataset.sceneState = "fallback";
  motionButton.hidden = true;
  turnButton.hidden = true;
  renderer?.dispose();
  renderer = null;
  needsRender = false;
}
function draw() {
  if (!paused) visualProgress = progress;
  const spread = Math.sin(ease(clamp((visualProgress - 0.25) / 0.5)) * Math.PI);
  meal.rotation.y = -0.35 + visualProgress * Math.PI * 2 + turn;
  meal.position.set(0, 0, 0);
  for (const part of ingredients.children) {
    const home = part.userData.home;
    if (home)
      part.position.set(
        home.x * (1 + spread * 0.12),
        home.y + spread * part.userData.lift,
        home.z * (1 + spread * 0.12),
      );
  }
  chopsticks.position.y = 1.6 + spread * 0.7;
  camera.position.set(
    0,
    5.5,
    Math.max(8.7, 7.4 / Math.max(camera.aspect, 0.45)),
  );
  camera.lookAt(0, 0.85, 0);
  renderer.render(scene, camera);
  root.dataset.sceneState = "ready";
}
function frame(time) {
  raf = 0;
  if (!canRun()) return;
  if (scrollDirty) {
    if (!shortScreen.matches)
      target = clamp(
        -root.getBoundingClientRect().top /
          Math.max(1, root.offsetHeight - window.innerHeight),
      );
    scrollDirty = false;
  }
  const dt =
    lastTime === null ? 1 / 60 : Math.min((time - lastTime) / 1000, 0.08);
  lastTime = time;
  const previous = progress,
    previousTurn = turn;
  progress = paused
    ? target
    : progress + (target - progress) * (1 - Math.exp(-dt * 12));
  turn = paused
    ? targetTurn
    : turn + (targetTurn - turn) * (1 - Math.exp(-dt * 12));
  if (Math.abs(target - progress) < 0.0002) progress = target;
  if (Math.abs(targetTurn - turn) < 0.0002) turn = targetTurn;
  setChapter(progress < 0.3 ? 0 : progress < 0.7 ? 1 : 2);
  progressBar.style.transform = "scaleX(" + progress + ")";
  needsRender = needsRender || previous !== progress || previousTurn !== turn;
  if (renderer && needsRender && time - lastPaint >= frameInterval) {
    try {
      draw();
      needsRender = false;
      lastPaint = time;
    } catch {
      fallback();
    }
  } else if (!renderer) needsRender = false;
  if (progress !== target || turn !== targetTurn || needsRender) invalidate();
}
async function requestScene() {
  if (building || renderer || failed || !canRun()) return;
  building = true;
  try {
    await buildScene();
  } catch {
    fallback();
  } finally {
    building = false;
  }
}
function queueScene() {
  if (paused || renderer || building || failed || idle !== null || !canRun())
    return;
  const start = () => {
    idle = null;
    requestScene();
  };
  idle = window.requestIdleCallback
    ? window.requestIdleCallback(start, { timeout: 1000 })
    : window.setTimeout(start, 200);
}
function cancelIdle() {
  if (idle === null) return;
  if (window.requestIdleCallback) window.cancelIdleCallback(idle);
  else clearTimeout(idle);
  idle = null;
}
function refreshActivity() {
  if (!canRun()) {
    stopFrames();
    cancelIdle();
  } else {
    needsRender = true;
    readScroll();
    queueScene();
  }
}
motionButton.addEventListener("click", () => {
  paused = !paused;
  updateMotionButton();
  if (!paused) requestScene();
  else cancelIdle();
  needsRender = true;
  invalidate();
});
turnButton.disabled = true;
turnButton.addEventListener("click", () => {
  targetTurn += Math.PI / 3;
  invalidate();
});
chapters.forEach((button, index) =>
  button.addEventListener("click", () => {
    const offsets = [0, 0.49, 1];
    if (shortScreen.matches) {
      target = offsets[index];
      invalidate();
      return;
    }
    window.scrollTo({
      top:
        window.scrollY +
        root.getBoundingClientRect().top +
        offsets[index] * Math.max(1, root.offsetHeight - window.innerHeight),
      behavior: paused ? "instant" : "smooth",
    });
  }),
);
window.addEventListener("scroll", readScroll, { passive: true });
media.addEventListener("change", () => {
  paused = media.matches || saveData;
  updateMotionButton();
  refreshActivity();
});
shortScreen.addEventListener("change", () => {
  readScroll();
});
document.addEventListener("visibilitychange", refreshActivity);
document.addEventListener("hawkerflow:session", (event) => {
  signedIn = event.detail.signedIn;
  refreshActivity();
});
const observer =
  "IntersectionObserver" in window
    ? new IntersectionObserver((entries) => {
        inView = entries[0].isIntersecting;
        refreshActivity();
      })
    : null;
observer?.observe(root);
window.addEventListener("pagehide", (event) => {
  suspended = true;
  stopFrames();
  cancelIdle();
  if (event.persisted) return;
  disposed = true;
  observer?.disconnect();
  resizeObserver?.disconnect();
  const geometries = new Set(),
    materials = new Set();
  scene?.traverse((object) => {
    if (object.geometry) geometries.add(object.geometry);
    (Array.isArray(object.material)
      ? object.material
      : [object.material]
    ).forEach((m) => {
      if (m) materials.add(m);
    });
  });
  geometries.forEach((g) => g.dispose());
  materials.forEach((m) => m.dispose());
  renderer?.dispose();
});
window.addEventListener("pageshow", () => {
  suspended = false;
  refreshActivity();
});
root.dataset.sceneState = "static";
setChapter(0);
updateMotionButton();
readScroll();
queueScene();

async function buildScene() {
  const T = await import("./vendor/three.module.min.js");
  if (!canRun() || disposed) return;
  renderer = new T.WebGLRenderer({
    canvas,
    antialias: !compact,
    alpha: true,
    powerPreference: "low-power",
  });
  renderer.setPixelRatio(
    Math.min(window.devicePixelRatio || 1, compact ? 1 : 1.25),
  );
  renderer.toneMapping = T.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.35;
  renderer.shadowMap.enabled = false;
  scene = new T.Scene();
  camera = new T.PerspectiveCamera(34, 1, 0.1, 80);
  scene.add(new T.HemisphereLight(0xfff8e8, 0x582938, 2.5));
  const key = new T.DirectionalLight(0xffeed8, 4);
  key.position.set(-4, 9, 7);
  scene.add(key);
  const rim = new T.DirectionalLight(0xffb9a2, 2.4);
  rim.position.set(5, 5, -5);
  scene.add(rim);
  const fill = new T.DirectionalLight(0xffffff, 1.1);
  fill.position.set(4, 3, 8);
  scene.add(fill);
  const material = (color, roughness = 0.65, extra = {}) =>
    new T.MeshStandardMaterial({ color, roughness, ...extra });
  const ceramic = material(0x57232e, 0.24, { metalness: 0.08 });
  const cream = material(0xf5e7cd, 0.37),
    rice = material(0xbda16d, 1),
    grain = material(0xe6c88e, 0.95);
  const green = material(0x385c35),
    paleGreen = material(0xb2ca75),
    chicken = material(0xcb8645, 0.42);
  const wood = material(0x75452d),
    white = material(0xfff5d8),
    yolk = material(0xedb238, 0.45),
    chilli = material(0x9e3224, 0.42);
  const mesh = (
    group,
    geometry,
    mat,
    position = [0, 0, 0],
    scale = [1, 1, 1],
  ) => {
    const m = new T.Mesh(geometry, mat);
    m.position.set(...position);
    m.scale.set(...scale);
    m.castShadow = false;
    m.receiveShadow = false;
    group.add(m);
    return m;
  };
  meal = new T.Group();
  scene.add(meal);
  const bowl = new T.Group();
  meal.add(bowl);
  const points = [
    [0.01, 0.08],
    [0.66, 0.08],
    [0.85, 0.12],
    [1.25, 0.32],
    [1.63, 0.65],
    [1.96, 1.03],
    [2.02, 1.12],
    [1.95, 1.17],
    [1.89, 1.08],
    [1.5, 0.7],
    [1, 0.4],
    [0.01, 0.31],
  ].map((p) => new T.Vector2(...p));
  mesh(bowl, new T.LatheGeometry(points, 48), ceramic);
  mesh(bowl, new T.CylinderGeometry(1.89, 1.89, 0.07, 64), cream, [0, 1.08, 0]);
  const lip = mesh(
    bowl,
    new T.TorusGeometry(1.97, 0.045, 12, 96),
    cream,
    [0, 1.14, 0],
  );
  lip.rotation.x = Math.PI / 2;
  mesh(
    bowl,
    new T.CylinderGeometry(0.65, 0.61, 0.12, 48),
    ceramic,
    [0, 0.025, 0],
  );
  const stripe = mesh(
    bowl,
    new T.TorusGeometry(1.65, 0.017, 8, 96),
    material(0xc4a16b, 0.4),
    [0, 0.72, 0],
  );
  stripe.rotation.x = Math.PI / 2;
  ingredients = new T.Group();
  meal.add(ingredients);
  const sphere = new T.SphereGeometry(1, 16, 10);
  const riceGroup = new T.Group();
  ingredients.add(riceGroup);
  mesh(riceGroup, sphere, rice, [-0.15, 1.08, 0], [1.6, 0.28, 1.55]);
  // Seeded instancing makes individual grains without hundreds of separate draws.
  let seed = 84123;
  const random = () => {
    seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
    return seed / 4294967296;
  };
  const grainCount = compact ? 280 : 620;
  const grains = new T.InstancedMesh(
      new T.SphereGeometry(1, 8, 6),
      grain,
      grainCount,
    ),
    dummy = new T.Object3D();
  for (let index = 0; index < grainCount; index++) {
    const r = Math.sqrt(random()) * 1.55,
      angle = random() * Math.PI * 2;
    dummy.position.set(
      Math.cos(angle) * r - 0.15,
      1.11 + 0.28 * Math.sqrt(1 - (r * r) / 2.5) + random() * 0.035,
      Math.sin(angle) * r,
    );
    dummy.scale.set(0.062, 0.028, 0.026);
    dummy.rotation.set(0, random() * Math.PI, random() * 0.4);
    dummy.updateMatrix();
    grains.setMatrixAt(index, dummy.matrix);
    // Warm variation keeps the grains readable against the cream ceramic.
    grains.setColorAt(index, new T.Color().setHSL(0.11, 0.22, 0.72 + random() * 0.25));
  }
  riceGroup.add(grains);
  const chickenGroup = new T.Group();
  chickenGroup.position.set(0.35, 1.4, -0.25);
  chickenGroup.rotation.y = -0.23;
  for (let index = 0; index < 6; index++) {
    mesh(
      chickenGroup,
      sphere,
      chicken,
      [index * 0.24 - 0.45, Math.sin(index * 0.5) * 0.025, 0],
      [0.15, 0.12, 0.65 - index * 0.025],
    );
    const score = mesh(
      chickenGroup,
      new T.BoxGeometry(0.012, 0.006, 0.85 - index * 0.025),
      material(0x97542f, 0.6),
      [index * 0.24 - 0.45, 0.115, 0],
    );
    score.rotation.y = 0.08;
  }
  ingredients.add(chickenGroup);
  const vegetables = new T.Group();
  vegetables.position.set(-0.95, 1.3, -0.5);
  for (let index = 0; index < 6; index++) {
    const leaf = mesh(
      vegetables,
      sphere,
      green,
      [
        Math.sin(index * 1.8) * 0.35,
        0.03 + index * 0.012,
        Math.cos(index * 1.7) * 0.3,
      ],
      [0.24, 0.055, 0.58],
    );
    leaf.rotation.y = index * 0.7;
    const stem = mesh(
      vegetables,
      new T.CylinderGeometry(0.025, 0.04, 0.55, 8),
      paleGreen,
      [Math.sin(index * 1.8) * 0.25, 0.065, Math.cos(index * 1.7) * 0.25],
    );
    stem.rotation.z = Math.PI / 2;
    stem.rotation.y = index * 0.7;
  }
  ingredients.add(vegetables);
  const cucumber = new T.Group();
  cucumber.position.set(-1.15, 1.31, 0.55);
  cucumber.rotation.y = -0.7;
  for (let index = 0; index < 3; index++) {
    mesh(cucumber, new T.CylinderGeometry(0.32, 0.32, 0.075, 32), green, [
      index * 0.28 - 0.25,
      index * 0.035,
      0,
    ]);
    mesh(cucumber, new T.CylinderGeometry(0.275, 0.275, 0.08, 32), paleGreen, [
      index * 0.28 - 0.25,
      index * 0.035 + 0.012,
      0,
    ]);
  }
  ingredients.add(cucumber);
  const eggs = new T.Group();
  eggs.position.set(0.55, 1.32, 0.88);
  mesh(eggs, sphere, white, [0, 0, 0], [0.4, 0.15, 0.48]);
  mesh(eggs, sphere, yolk, [0, 0.11, 0.035], [0.21, 0.06, 0.25]);
  ingredients.add(eggs);
  const garnish = new T.Group();
  garnish.position.set(-0.25, 1.44, 0.5);
  for (let index = 0; index < 7; index++) {
    const ring = mesh(
      garnish,
      new T.TorusGeometry(0.075, 0.018, 8, 20),
      index % 2 ? green : chilli,
      [(random() - 0.5) * 1.2, random() * 0.04, (random() - 0.5) * 0.8],
    );
    ring.rotation.x = Math.PI / 2 + 0.25;
  }
  ingredients.add(garnish);
  ingredients.children.forEach((part, index) => {
    part.userData.home = part.position.clone();
    part.userData.lift = 0.3 + index * 0.14;
  });
  chopsticks = new T.Group();
  chopsticks.position.set(0.9, 1.6, -0.95);
  chopsticks.rotation.set(0, -0.5, -0.06);
  meal.add(chopsticks);
  for (const x of [-0.12, 0.12]) {
    const stick = mesh(
      chopsticks,
      new T.CylinderGeometry(0.026, 0.042, 4.7, 12),
      wood,
      [x, 0, -0.25],
    );
    stick.rotation.x = Math.PI / 2;
  }
  function resize() {
    viewWidth = stage.clientWidth;
    viewHeight = stage.clientHeight;
    if (!viewWidth || !viewHeight) return;
    renderer.setSize(viewWidth, viewHeight, false);
    camera.aspect = viewWidth / viewHeight;
    camera.updateProjectionMatrix();
    needsRender = true;
    readScroll();
  }
  window.addEventListener("resize", resize);
  if ("ResizeObserver" in window) {
    resizeObserver = new ResizeObserver(resize);
    resizeObserver.observe(stage);
  }
  resize();
  turnButton.disabled = false;
  updateMotionButton();
  needsRender = true;
  invalidate();
  canvas.addEventListener("webglcontextlost", (event) => {
    event.preventDefault();
    contextLost = true;
    root.dataset.sceneState = "fallback";
    turnButton.disabled = true;
    stopFrames();
  });
  canvas.addEventListener("webglcontextrestored", () => {
    contextLost = false;
    turnButton.disabled = false;
    lastPaint = -Infinity;
    needsRender = true;
    invalidate();
  });
}

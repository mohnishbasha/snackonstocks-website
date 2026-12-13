// SnackOnStocks 3D market map. Source for assets/scene3d.js (bundled with three.js by esbuild; see README).
import * as THREE from "three";

const css = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();

function pct(item) {
  if (item.dir === "flat") return 0;
  const m = String(item.change).replace(/−/g, "-").match(/-?\d+(\.\d+)?/);
  if (!m) return 0;
  let v = parseFloat(m[0]);
  if (/bp/i.test(item.change)) v = v / 10; // basis points, scaled to sit beside percentages
  return v;
}

function label(text, color, size = 44, weight = 600) {
  const c = document.createElement("canvas");
  const g = c.getContext("2d");
  const font = `${weight} ${size}px Inter, -apple-system, "Segoe UI", system-ui, sans-serif`;
  g.font = font;
  c.width = Math.ceil(g.measureText(text).width) + 16;
  c.height = size + 16;
  g.font = font;
  g.fillStyle = color;
  g.textBaseline = "middle";
  g.fillText(text, 8, c.height / 2);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 4;
  const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex, transparent: true, depthWrite: false }));
  const h = 0.46 * (size / 44);
  sp.scale.set((h * c.width) / c.height, h, 1);
  return sp;
}

export function mount(stage, data) {
  const canvas = stage.querySelector("canvas");
  const tip = stage.querySelector(".stage-tip");
  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
  } catch (e) {
    return null;
  }
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(38, 2, 0.1, 200);
  const world = new THREE.Group();
  scene.add(world);
  scene.add(new THREE.HemisphereLight(0xffffff, 0x223322, 1.15));
  const key = new THREE.DirectionalLight(0xffffff, 1.6);
  key.position.set(6, 12, 8);
  scene.add(key);
  const glow = new THREE.PointLight(0xe9a23b, 30, 40);
  glow.position.set(-10, 6, -6);
  scene.add(glow);

  const MAX_PER_ROW = 8; // keep the map legible; the ticker and edition carry the full lists
  const rows = data.rows.filter((r) => r.items && r.items.length).map((r) => ({ label: r.label, items: r.items.slice(0, MAX_PER_ROW) }));
  const GAP_X = 1.55, GAP_Z = 2.1, W = 0.8;
  const maxN = Math.max(...rows.map((r) => r.items.length));
  const spanX = (maxN - 1) * GAP_X, spanZ = (rows.length - 1) * GAP_Z;
  const bars = [];
  const geo = new THREE.BoxGeometry(W, 1, W);
  let mesh, disposables = [];

  function build() {
    while (world.children.length) world.remove(world.children[0]);
    disposables.forEach((d) => d.dispose && d.dispose());
    disposables = [];
    bars.length = 0;
    const up = new THREE.Color(css("--up")), dn = new THREE.Color(css("--dn")), flat = new THREE.Color(css("--ink-grey"));
    const ink = css("--ink"), soft = css("--ink-soft"), brand = css("--brand-soft");
    const total = rows.reduce((n, r) => n + r.items.length, 0);
    const mat = new THREE.MeshStandardMaterial({ roughness: 0.35, metalness: 0.15, transparent: true, opacity: 0.93 });
    mesh = new THREE.InstancedMesh(geo, mat, total);
    disposables.push(mat);
    const m4 = new THREE.Matrix4();
    let i = 0;
    rows.forEach((row, r) => {
      const z = r * GAP_Z - spanZ / 2;
      const rl = label(row.label.toUpperCase(), brand, 40, 700);
      rl.center.set(1, 0.5);
      rl.position.set(-spanX / 2 - 1.0, 0.25, z);
      world.add(rl);
      disposables.push(rl.material.map, rl.material);
      row.items.forEach((item, c) => {
        const x = c * GAP_X - spanX / 2;
        const p = pct(item);
        const h = item.dir === "flat" ? 0.3 : 0.3 + Math.min(Math.abs(p), 12) * 0.55;
        const down = item.dir === "down";
        m4.makeScale(1, h, 1);
        m4.setPosition(x, down ? -h / 2 : h / 2, z);
        mesh.setMatrixAt(i, m4);
        mesh.setColorAt(i, item.dir === "up" ? up : down ? dn : flat);
        const nl = label(item.name, ink, 36, 600);
        nl.position.set(x, (down ? 0 : h) + 0.38, z);
        world.add(nl);
        disposables.push(nl.material.map, nl.material);
        bars.push({ item, row: row.label });
        i++;
      });
    });
    mesh.instanceMatrix.needsUpdate = true;
    mesh.instanceColor.needsUpdate = true;
    world.add(mesh);
    // Floor: a translucent slab at zero so gains rise above it and losses sink below.
    const floorMat = new THREE.MeshBasicMaterial({ color: new THREE.Color(brand), transparent: true, opacity: 0.1, side: THREE.DoubleSide, depthWrite: false });
    const floor = new THREE.Mesh(new THREE.PlaneGeometry(spanX + 3.2, spanZ + 2.6), floorMat);
    floor.rotation.x = -Math.PI / 2;
    world.add(floor);
    const grid = new THREE.GridHelper(Math.max(spanX, spanZ) + 6, 24, new THREE.Color(soft), new THREE.Color(soft));
    grid.material.transparent = true;
    grid.material.opacity = 0.13;
    grid.position.y = -0.002;
    world.add(grid);
    disposables.push(floorMat, floor.geometry, grid.material, grid.geometry);
  }
  build();

  // Camera orbit: slow auto-rotation, drag to steer.
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)");
  let az = -0.5, el = 0.42, dragging = false, lastX = 0, lastY = 0, idle = 0, visible = true, raf = 0, alive = true;
  function place() {
    const narrow = stage.clientWidth < 640;
    const dist = Math.max(spanX, spanZ) * (narrow ? 2.15 : 0.9) + 7.5;
    camera.position.set(Math.sin(az) * Math.cos(el) * dist, Math.sin(el) * dist, Math.cos(az) * Math.cos(el) * dist);
    camera.lookAt(narrow ? -1.4 : -1.7, -0.5, 0);
  }
  function resize() {
    const w = stage.clientWidth, h = stage.clientHeight;
    if (!w || !h) return;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    draw();
  }
  function draw() {
    place();
    renderer.render(scene, camera);
  }
  function tick() {
    raf = 0;
    if (!alive || !visible || document.hidden) return;
    if (!dragging && !reduce.matches) {
      idle++;
      if (idle > 90) az += 0.0016;
    }
    draw();
    if (!reduce.matches || dragging) raf = requestAnimationFrame(tick);
  }
  const kick = () => { if (!raf && alive) raf = requestAnimationFrame(tick); };

  const ray = new THREE.Raycaster(), ptr = new THREE.Vector2();
  function hover(e) {
    const b = canvas.getBoundingClientRect();
    ptr.set(((e.clientX - b.left) / b.width) * 2 - 1, -((e.clientY - b.top) / b.height) * 2 + 1);
    ray.setFromCamera(ptr, camera);
    const hit = ray.intersectObject(mesh)[0];
    if (hit && hit.instanceId != null) {
      const { item, row } = bars[hit.instanceId];
      tip.textContent = "";
      const b1 = document.createElement("b"); b1.textContent = item.name;
      const s1 = document.createElement("span"); s1.textContent = ` ${item.value} `;
      const e1 = document.createElement("em"); e1.textContent = item.change;
      e1.className = item.dir === "up" ? "up" : item.dir === "down" ? "dn" : "fl";
      const r1 = document.createElement("i"); r1.textContent = row;
      tip.append(r1, b1, s1, e1);
      tip.style.left = Math.min(e.clientX - b.left + 14, b.width - 190) + "px";
      tip.style.top = Math.max(e.clientY - b.top - 44, 6) + "px";
      tip.hidden = false;
    } else tip.hidden = true;
  }
  const onDown = (e) => { dragging = true; idle = 0; lastX = e.clientX; lastY = e.clientY; canvas.setPointerCapture(e.pointerId); kick(); };
  const onMove = (e) => {
    if (dragging) {
      az -= (e.clientX - lastX) * 0.006;
      el = Math.min(1.25, Math.max(0.12, el + (e.clientY - lastY) * 0.004));
      lastX = e.clientX; lastY = e.clientY; idle = 0; tip.hidden = true;
      kick();
    } else if (e.pointerType !== "touch") hover(e);
  };
  const onUp = (e) => { dragging = false; try { canvas.releasePointerCapture(e.pointerId); } catch (_) {} };
  const onLeave = () => { tip.hidden = true; };
  const onKey = (e) => {
    if (e.key === "ArrowLeft") az -= 0.12; else if (e.key === "ArrowRight") az += 0.12;
    else if (e.key === "ArrowUp") el = Math.min(1.25, el + 0.08); else if (e.key === "ArrowDown") el = Math.max(0.12, el - 0.08);
    else return;
    e.preventDefault(); idle = 0; draw(); kick();
  };
  canvas.addEventListener("pointerdown", onDown);
  canvas.addEventListener("pointermove", onMove);
  canvas.addEventListener("pointerup", onUp);
  canvas.addEventListener("pointercancel", onUp);
  canvas.addEventListener("pointerleave", onLeave);
  canvas.addEventListener("keydown", onKey);

  const ro = new ResizeObserver(resize);
  ro.observe(stage);
  const io = new IntersectionObserver((es) => { visible = es[0].isIntersecting; if (visible) kick(); });
  io.observe(stage);
  const onVis = () => { if (!document.hidden) kick(); };
  document.addEventListener("visibilitychange", onVis);
  const scheme = window.matchMedia("(prefers-color-scheme: light)");
  const onScheme = () => { build(); draw(); };
  scheme.addEventListener("change", onScheme);
  reduce.addEventListener("change", kick);
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(() => { if (alive) { build(); draw(); } });
  resize();
  kick();

  return function destroy() {
    alive = false;
    cancelAnimationFrame(raf);
    ro.disconnect(); io.disconnect();
    document.removeEventListener("visibilitychange", onVis);
    scheme.removeEventListener("change", onScheme);
    reduce.removeEventListener("change", kick);
    canvas.removeEventListener("pointerdown", onDown);
    canvas.removeEventListener("pointermove", onMove);
    canvas.removeEventListener("pointerup", onUp);
    canvas.removeEventListener("pointercancel", onUp);
    canvas.removeEventListener("pointerleave", onLeave);
    canvas.removeEventListener("keydown", onKey);
    disposables.forEach((d) => d.dispose && d.dispose());
    geo.dispose();
    renderer.dispose();
  };
}

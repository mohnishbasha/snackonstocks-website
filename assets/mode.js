/* SnackOnStocks 2D / 3D display mode. 2D is the default; 3D loads three.js on demand and adds a market map. */
(function () {
  var self = document.currentScript;
  var base = new URL(".", self.src);
  var ver = new URL(self.src).search;
  var KEY = "sos-mode";
  var root = document.documentElement;
  var buttons = [].slice.call(document.querySelectorAll(".mode button"));
  var stage = null, destroy = null, token = 0;

  function saved() { try { return localStorage.getItem(KEY) === "3d" ? "3d" : "2d"; } catch (e) { return "2d"; } }
  function save(m) { try { localStorage.setItem(KEY, m); } catch (e) {} }
  function mark(m) {
    root.classList.toggle("mode-3d", m === "3d");
    buttons.forEach(function (b) { b.setAttribute("aria-pressed", String(b.dataset.mode === m)); });
  }
  function note(text) { if (stage) stage.querySelector(".stage-note").textContent = text; }

  function open() {
    var my = ++token;
    var wrap = document.querySelector("main .wrap");
    if (!wrap) return;
    stage = document.createElement("section");
    stage.className = "sec stage";
    stage.innerHTML = '<h2>3D market map</h2><div class="stage-view"><canvas tabindex="0" role="img" aria-label="3D market map: one bar per ticker item, rising above the floor for gains and sinking below it for losses. The same figures are in the ticker and the edition text."></canvas><div class="stage-tip" hidden></div></div><p class="cap stage-note">Loading the 3D view…</p>';
    var tk = wrap.querySelector(".tk-src") || wrap.querySelector(".tk");
    if (tk) tk.after(stage); else wrap.prepend(stage);
    Promise.all([
      import(new URL("scene3d.js" + ver, base).href),
      fetch(new URL("market.json" + ver, base).href).then(function (r) { if (!r.ok) throw new Error("data"); return r.json(); })
    ]).then(function (res) {
      if (my !== token || !stage) return;
      destroy = res[0].mount(stage, res[1]);
      if (!destroy) { note("This browser could not start WebGL, so the 3D view is unavailable. The 2D page has the same figures."); return; }
      note("Figures from the " + res[1].label + " edition. The first eight items of each ticker row: bars rise for gains and sink for losses, and grey bars are economic readings. Drag or use the arrow keys to rotate, and point at a bar for its value.");
    }).catch(function () {
      if (my !== token) return;
      note("The 3D view could not load. The 2D page has the same figures.");
    });
  }
  function close() {
    token++;
    if (destroy) { destroy(); destroy = null; }
    if (stage) { stage.remove(); stage = null; }
  }
  function set(m, persist) {
    mark(m);
    if (persist) save(m);
    if (m === "3d" && !stage) open();
    if (m === "2d") close();
  }
  buttons.forEach(function (b) { b.addEventListener("click", function () { set(b.dataset.mode, true); }); });
  set(saved(), false);
})();

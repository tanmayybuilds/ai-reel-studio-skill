// A small toon-shaded 3D world, driven only by time, so every render is identical. HyperFrames seeks it frame by frame.
// The scene comes from window.SPEC (see references/worlds.md). Units: 1 = about a metre. y is up. The camera looks at -z.
/* global THREE, gsap */
(() => {
  const SPEC = window.SPEC, B = window.BRAND;
  const W = 1080, H = 1920, T = SPEC.duration;
  const NAMED = {brand: B.main, brandLight: B.onDark, brandDark: B.onLight, white: '#ffffff', ink: '#1b2130', grey: '#9aa3b2', dark: '#2a3142', red: '#f0483e', green: '#35c46a',
    yellow: '#ffcf33', blue: '#3f8cf0', teal: '#2fb8ac', purple: '#8a63e8', orange: '#ff8b3d', pink: '#ff7fb0', skin: '#f6d7bd', wood: '#b97a4a', sky: '#7cc4ff', cream: '#f4ead8'};
  const col = c => new THREE.Color(NAMED[c] ?? c ?? '#cccccc');
  let seed = SPEC.seed ?? 7;
  const rnd = (a = 0, b = 1) => { seed = (seed * 16807) % 2147483647; return a + (b - a) * (seed / 2147483647); };
  const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
  const smooth = p => { p = clamp(p); return p * p * (3 - 2 * p); };
  const back = p => { p = clamp(p); const c = 1.7; return 1 + (c + 1) * (p - 1) ** 3 + c * (p - 1) ** 2; };
  const lerp = (a, b, p) => a + (b - a) * p;
  const v3 = a => new THREE.Vector3(...a);

  const renderer = new THREE.WebGLRenderer({canvas: document.querySelector('#gl'), antialias: true, preserveDrawingBuffer: true});
  renderer.setSize(W, H, false);
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFShadowMap;
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(SPEC.fov ?? 38, W / H, .1, 400);
  const ticks = [];

  // ---- materials: three-step toon shading ----
  const steps = new THREE.DataTexture(new Uint8Array([150, 205, 255].flatMap(v => [v, v, v, 255])), 3, 1);
  steps.minFilter = steps.magFilter = THREE.NearestFilter; steps.needsUpdate = true;
  const mats = new Map();
  function mat(c, o = {}) {
    const key = `${c}|${JSON.stringify(o)}`;
    if (!mats.has(key)) {
      const m = o.glow ? new THREE.MeshBasicMaterial({color: col(c)}) : new THREE.MeshToonMaterial({color: col(c), gradientMap: steps});
      if (o.opacity !== undefined) Object.assign(m, {transparent: true, opacity: o.opacity, depthWrite: false});
      if (o.wire) m.wireframe = true;
      mats.set(key, m);
    }
    return mats.get(key);
  }
  function mesh(geo, c, o = {}, parent) {
    const m = new THREE.Mesh(geo, c.isMaterial ? c : mat(c, o.mat));
    if (o.p) m.position.set(...o.p);
    if (o.r) m.rotation.set(...o.r);
    if (o.s) m.scale.set(...(Array.isArray(o.s) ? o.s : [o.s, o.s, o.s]));
    m.castShadow = !o.flat; m.receiveShadow = true;
    if (parent) parent.add(m);
    return m;
  }
  const rounded = (w, h, d, r = .08) => {
    r = Math.min(r, w / 2 - .001, h / 2 - .001);
    const s = new THREE.Shape(), x = -w / 2, y = -h / 2;
    s.moveTo(x + r, y); s.lineTo(x + w - r, y); s.quadraticCurveTo(x + w, y, x + w, y + r); s.lineTo(x + w, y + h - r); s.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
    s.lineTo(x + r, y + h); s.quadraticCurveTo(x, y + h, x, y + h - r); s.lineTo(x, y + r); s.quadraticCurveTo(x, y, x + r, y);
    const g = new THREE.ExtrudeGeometry(s, {depth: d, bevelEnabled: false, curveSegments: 5}); g.translate(0, 0, -d / 2); return g;
  };
  const box = (w, h, d) => new THREE.BoxGeometry(w, h, d);
  const cyl = (a, b, h, n = 24) => new THREE.CylinderGeometry(a, b, h, n);
  const ball = (r, n = 24) => new THREE.SphereGeometry(r, n, Math.round(n * .7));

  // ---- text painted on a panel ----
  function textPanel(text, w, h, {bg = 'ink', fg = 'yellow', border, mono, px = 150} = {}) {
    const c = document.createElement('canvas'); c.width = Math.round(w * px * 2); c.height = Math.round(h * px * 2);
    const g = c.getContext('2d'), lines = String(text).split('|');
    const draw = () => {
      g.fillStyle = `#${col(bg).getHexString()}`; g.fillRect(0, 0, c.width, c.height);
      if (border) { g.strokeStyle = `#${col(border).getHexString()}`; g.lineWidth = c.height * .06; g.strokeRect(0, 0, c.width, c.height); }
      let size = c.height / lines.length * .74;
      const face = s => { g.font = `900 ${s}px ${mono ? 'ui-monospace, Menlo, monospace' : 'Archivo, Arial Black, sans-serif'}`; };
      face(size); const widest = Math.max(...lines.map(l => g.measureText(l).width)); size *= Math.min(1, c.width * .88 / widest); face(size);
      g.textAlign = 'center'; g.textBaseline = 'middle';
      lines.forEach((l, i) => { g.fillStyle = `#${col(i ? 'white' : fg).getHexString()}`; g.fillText(l, c.width / 2, c.height * (i + .54) / lines.length); });
    };
    draw();
    const tex = new THREE.CanvasTexture(c); tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = 8;
    document.fonts.load('900 60px Archivo').then(() => { draw(); tex.needsUpdate = true; });
    return new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({map: tex}));
  }

  // ---- models: each returns a group standing on y = 0 ----
  const MODELS = {
    tower(o) {
      const g = new THREE.Group(), w = o.w ?? 3, h = o.h ?? 9, d = o.d ?? w, c = o.color ?? 'blue';
      mesh(box(w, h, d), c, {p: [0, h / 2, 0]}, g); mesh(box(w * 1.06, .22, d * 1.06), c, {p: [0, h, 0]}, g);
      if (rnd() > .5) mesh(box(w * .5, .8, d * .5), c, {p: [0, h + .4, 0]}, g);
      const cols = Math.max(2, Math.round(w / .75)), rows = Math.max(3, Math.round(h / .95)), n = cols * rows * 2;
      const lit = new THREE.InstancedMesh(box(w / cols * .55, h / rows * .5, .05), mat(o.window ?? (SPEC.time === 'night' ? 'yellow' : 'white'), {glow: true, opacity: SPEC.time === 'night' ? .95 : .75}), n);
      const m = new THREE.Matrix4(), q = new THREE.Quaternion(); let k = 0;
      for (let i = 0; i < cols; i++) for (let j = 0; j < rows; j++) for (const side of [0, 1]) {
        if (rnd() < .2) { m.makeScale(0, 0, 0); lit.setMatrixAt(k++, m); continue; }
        const u = (i + .5) / cols - .5, y = (j + .6) / rows * h * .96;
        q.setFromAxisAngle(new THREE.Vector3(0, 1, 0), side ? Math.PI / 2 : 0);
        m.compose(side ? new THREE.Vector3(w / 2 + .02, y, u * d) : new THREE.Vector3(u * w, y, d / 2 + .02), q, new THREE.Vector3(1, 1, 1)); lit.setMatrixAt(k++, m);
      }
      g.add(lit);
      if (o.sign ?? o.text) { const s = textPanel(o.sign ?? o.text, w * 1.25, w * .5, {fg: 'brandLight'}); s.position.set(0, h + w * .42, d / 2 + .1); g.add(s); mesh(box(w * 1.33, w * .58, .16), 'ink', {p: [0, h + w * .42, d / 2]}, g); }
      return g;
    },
    server(o) {
      const g = new THREE.Group(), w = o.w ?? 1.2, h = o.h ?? 2.4, n = Math.round(h / .3);
      mesh(rounded(w, h, w * .9), 'ink', {p: [0, h / 2, 0]}, g);
      for (let i = 0; i < n; i++) {
        mesh(box(w * .84, .2, .04), 'dark', {p: [0, (i + .6) * h / (n + .2), w * .46]}, g);
        for (let k = 0; k < 3; k++) { const l = mesh(ball(.035, 8), k ? 'green' : 'brandLight', {mat: {glow: true}, p: [w * (-.32 + k * .1), (i + .6) * h / (n + .2), w * .49], flat: 1}, g); const ph = rnd(0, 6); ticks.push(t => { l.visible = Math.sin(t * 9 + ph) > -.5; }); }
      }
      return g;
    },
    tree(o) { const g = new THREE.Group(), h = o.h ?? 1.6; mesh(cyl(.09, .13, h * .5), 'wood', {p: [0, h * .25, 0]}, g); mesh(ball(h * .36, 10), o.color ?? 'green', {p: [0, h * .75, 0]}, g); mesh(ball(h * .25, 10), o.color ?? 'green', {p: [h * .2, h * .58, .1]}, g); return g; },
    cloud(o) { const g = new THREE.Group(); for (const [x, y, r] of [[0, 0, 1], [1, -.1, .72], [-1, -.15, .7], [.4, .45, .7]]) mesh(ball(r, 14), 'white', {p: [x, y, 0], flat: 1}, g); const x0 = o.pos?.[0] ?? 0, v = rnd(.12, .3); ticks.push(t => { g.position.x = x0 + v * t; }); return g; },
    lamp() { const g = new THREE.Group(); mesh(cyl(.05, .07, 3), 'dark', {p: [0, 1.5, 0]}, g); mesh(box(.7, .08, .16), 'dark', {p: [.3, 3, 0]}, g); mesh(ball(.13), 'yellow', {mat: {glow: true}, p: [.6, 2.9, 0], flat: 1}, g); return g; },
    car(o) {
      const g = new THREE.Group(), c = o.color ?? 'brand';
      mesh(rounded(2.2, .55, 1, .2), c, {p: [0, .5, 0]}, g); mesh(rounded(1.2, .5, .9, .2), 'white', {p: [-.1, .95, 0]}, g);
      for (const x of [-.7, .7]) for (const z of [-.5, .5]) mesh(cyl(.24, .24, .14), 'ink', {p: [x, .25, z], r: [Math.PI / 2, 0, 0]}, g);
      return g;
    },
    suitcase(o) {
      const g = new THREE.Group(), c = o.color ?? 'brand';
      mesh(rounded(1.1, 1.5, .5, .14), c, {p: [0, .95, 0]}, g);
      for (const x of [-.28, 0, .28]) mesh(box(.05, 1.3, .53), 'brandDark', {p: [x, .95, 0]}, g);
      for (const x of [-.25, .25]) mesh(cyl(.025, .025, .8), 'grey', {p: [x, 2, -.12]}, g);
      mesh(box(.62, .08, .1), 'ink', {p: [0, 2.4, -.12]}, g);
      for (const x of [-.4, .4]) mesh(ball(.11), 'ink', {p: [x, .1, 0]}, g);
      return g;
    },
    laptop(o) {
      const g = new THREE.Group();
      mesh(rounded(2, 1.3, .09, .08), 'grey', {p: [0, .06, 0], r: [-Math.PI / 2, 0, 0]}, g);
      const lid = new THREE.Group(); lid.position.set(0, .1, -.62); lid.rotation.x = -.25; g.add(lid);
      mesh(rounded(2, 1.35, .07, .08), 'dark', {p: [0, .68, 0]}, lid);
      const s = o.text ? textPanel(o.text, 1.8, 1.14, {bg: o.screen ?? 'ink', fg: 'brandLight'}) : mesh(new THREE.PlaneGeometry(1.8, 1.14), o.screen ?? 'brandLight', {mat: {glow: true}, flat: 1});
      s.position.set(0, .68, .045); lid.add(s); return g;
    },
    phone(o) { const g = new THREE.Group(); mesh(rounded(1, 2, .12, .16), 'ink', {p: [0, 1, 0]}, g); const s = o.text ? textPanel(o.text, .86, 1.7, {bg: o.screen ?? 'white', fg: 'brandDark'}) : mesh(new THREE.PlaneGeometry(.86, 1.7), o.screen ?? 'brandLight', {mat: {glow: true}, flat: 1}); s.position.set(0, 1, .065); g.add(s); return g; },
    screen(o) { const g = new THREE.Group(), w = o.w ?? 4, h = o.h ?? 2.3; mesh(rounded(w + .24, h + .24, .14, .1), 'ink', {p: [0, h / 2 + .8, 0]}, g); const s = textPanel(o.text ?? '', w, h, {bg: o.screen ?? 'ink', fg: 'brandLight'}); s.position.set(0, h / 2 + .8, .08); g.add(s); mesh(cyl(.07, .07, .9), 'grey', {p: [0, .4, -.05]}, g); mesh(cyl(.6, .7, .08), 'grey', {p: [0, .04, 0]}, g); return g; },
    sign(o) { const g = new THREE.Group(), w = o.w ?? 2.4, h = o.h ?? 1; mesh(box(w + .14, h + .14, .12), 'ink', {p: [0, 2 + h / 2, 0]}, g); const s = textPanel(o.text ?? '', w, h, {bg: o.bg ?? 'ink', fg: o.fg ?? 'brandLight'}); s.position.set(0, 2 + h / 2, .07); g.add(s); for (const x of [-w * .35, w * .35]) mesh(cyl(.05, .05, 2), 'grey', {p: [x, 1, -.04]}, g); return g; },
    rocket(o) {
      const g = new THREE.Group(), body = new THREE.Group(); g.add(body);
      mesh(cyl(.55, .65, 2.6), 'white', {p: [0, 2, 0]}, body); mesh(new THREE.ConeGeometry(.55, 1.1, 24), o.color ?? 'brand', {p: [0, 3.85, 0]}, body); mesh(cyl(.24, .24, .1), 'sky', {p: [0, 2.5, .57], r: [Math.PI / 2, 0, 0]}, body);
      for (let i = 0; i < 3; i++) { const a = i / 3 * Math.PI * 2 + .5; mesh(box(.1, .9, .7), o.color ?? 'brand', {p: [Math.sin(a) * .8, .95, Math.cos(a) * .8], r: [0, a, 0]}, body); }
      if (o.launchAt !== undefined) {
        const fire = mesh(new THREE.ConeGeometry(.45, 1.6, 16), 'yellow', {mat: {glow: true}, p: [0, 0, 0], r: [Math.PI, 0, 0], flat: 1}, body);
        ticks.push(t => { const q = t - o.launchAt; fire.visible = q > -.4; fire.scale.y = 1 + .3 * Math.sin(t * 60); body.position.y = q > 0 ? 3 * q * q : 0; body.position.x = q > -.4 && q < .1 ? .04 * Math.sin(t * 80) : 0; });
      }
      return g;
    },
    globe(o) {
      const g = new THREE.Group(), r = o.r ?? 1.4, c = o.color ?? 'brandLight', s = new THREE.Group(); s.position.y = r + .5; g.add(s);
      mesh(ball(r * .96, 24), c, {mat: {glow: true, opacity: .16}, flat: 1}, s); mesh(ball(r, 16), c, {mat: {glow: true, wire: true, opacity: .55}, flat: 1}, s);
      for (let i = 0; i < 9; i++) { const a = rnd(0, 6.3), b = rnd(-1, 1), q = Math.sqrt(1 - b * b); mesh(ball(.06, 8), 'white', {mat: {glow: true}, p: [Math.cos(a) * q * r, b * r, Math.sin(a) * q * r], flat: 1}, s); }
      mesh(cyl(r * .6, r * .75, .16), 'dark', {p: [0, .1, 0]}, g); ticks.push(t => { s.rotation.y = t * .5; }); return g;
    },
    chart(o) { const g = new THREE.Group(), raw = o.values ?? [1, 1.6, 2.4, 3.6], top = Math.max(...raw), v = raw.map(x => Math.max(.08, x / top * (o.h ?? 3.4))), at = o.at ?? 0; v.forEach((h, i) => { const b = mesh(box(.6, 1, .6), i === v.length - 1 ? 'brand' : 'grey', {p: [(i - (v.length - 1) / 2) * .85, 0, 0]}, g); ticks.push(t => { const p = Math.max(.001, back((t - at - i * .12) / .5)); b.scale.y = h * p; b.position.y = h * p / 2; }); }); return g; },
    coins(o) { const g = new THREE.Group(), n = o.n ?? 8, at = o.at ?? 0; for (let i = 0; i < n; i++) { const c = mesh(cyl(.42, .42, .13), i % 2 ? 'yellow' : 'orange', {p: [rnd(-.05, .05), .07 + i * .135, rnd(-.05, .05)]}, g); ticks.push(t => { c.visible = t >= at + i * .07; }); } return g; },
    bulb() { const g = new THREE.Group(); mesh(ball(.6), 'yellow', {mat: {glow: true}, p: [0, 1.3, 0], flat: 1}, g); mesh(cyl(.28, .24, .4), 'grey', {p: [0, .6, 0]}, g); mesh(ball(.95), 'yellow', {mat: {glow: true, opacity: .18}, p: [0, 1.3, 0], flat: 1}, g); return g; },
    desk(o) { const g = new THREE.Group(), w = o.w ?? 3; mesh(box(w, .12, 1.4), o.color ?? 'wood', {p: [0, 1.1, 0]}, g); for (const x of [-w / 2 + .15, w / 2 - .15]) for (const z of [-.55, .55]) mesh(box(.1, 1.1, .1), 'dark', {p: [x, .55, z]}, g); return g; },
    chair(o) { const g = new THREE.Group(), c = o.color ?? 'brand'; mesh(rounded(.9, .14, .9, .06), c, {p: [0, .75, 0]}, g); mesh(rounded(.9, 1.1, .14, .1), c, {p: [0, 1.4, -.42]}, g); mesh(cyl(.05, .05, .7), 'grey', {p: [0, .36, 0]}, g); mesh(cyl(.4, .45, .07), 'dark', {p: [0, .04, 0]}, g); return g; },
    door(o) { const g = new THREE.Group(); mesh(box(1.9, 3.1, .2), 'white', {p: [0, 1.55, 0]}, g); mesh(box(1.5, 2.8, .24), o.color ?? 'brand', {p: [0, 1.4, 0]}, g); mesh(ball(.09), 'yellow', {p: [.55, 1.35, .17]}, g); if (o.text) { const s = textPanel(o.text, 1.9, .5, {}); s.position.set(0, 3.45, .1); g.add(s); } return g; },
    trophy() { const g = new THREE.Group(); mesh(cyl(.6, .3, .9), 'yellow', {p: [0, 1.4, 0]}, g); mesh(cyl(.09, .09, .5), 'yellow', {p: [0, .75, 0]}, g); mesh(box(.8, .4, .8), 'dark', {p: [0, .25, 0]}, g); for (const x of [-.6, .6]) mesh(new THREE.TorusGeometry(.25, .06, 10, 24), 'yellow', {p: [x, 1.5, 0]}, g); return g; },
    gear(o) { const g = new THREE.Group(), s = new THREE.Group(); s.position.y = 1; g.add(s); mesh(cyl(.72, .72, .28), o.color ?? 'grey', {r: [Math.PI / 2, 0, 0]}, s); for (let i = 0; i < 8; i++) { const a = i * Math.PI / 4; mesh(box(.26, .3, .28), o.color ?? 'grey', {p: [Math.cos(a) * .82, Math.sin(a) * .82, 0], r: [0, 0, a + Math.PI / 2]}, s); } mesh(cyl(.24, .24, .3), 'ink', {r: [Math.PI / 2, 0, 0]}, s); ticks.push(t => { s.rotation.z = t * 1.2 * (o.dir ?? 1); }); return g; },
    flag(o) { const g = new THREE.Group(); mesh(cyl(.04, .04, 2.6), 'grey', {p: [0, 1.3, 0]}, g); const f = textPanel(o.text ?? '', 1.5, .9, {bg: 'brand', fg: 'white'}); f.material.side = THREE.DoubleSide; f.position.set(.78, 2.1, 0); g.add(f); ticks.push(t => { f.rotation.y = .18 * Math.sin(t * 3); }); return g; },
    crate(o) { const g = new THREE.Group(), s = o.s ?? 1; mesh(rounded(s, s, s, .05), o.color ?? 'wood', {p: [0, s / 2, 0]}, g); mesh(box(s * 1.02, .1, s * 1.02), 'brand', {p: [0, s / 2, 0]}, g); return g; },
    clock(o) { const g = new THREE.Group(), s = new THREE.Group(); s.position.y = 1.3; g.add(s); mesh(cyl(1.1, 1.1, .2), 'brand', {r: [Math.PI / 2, 0, 0]}, s); mesh(cyl(.95, .95, .22), 'white', {r: [Math.PI / 2, 0, 0]}, s); const hand = (l, w) => { const h = new THREE.Group(); mesh(box(w, l, .05), 'ink', {p: [0, l / 2, .14], flat: 1}, h); s.add(h); return h; }; const a = hand(.75, .07), b = hand(.5, .1); ticks.push(t => { a.rotation.z = -t * (o.speed ?? 3); b.rotation.z = -t * (o.speed ?? 3) / 12; }); return g; },
    // Plain shapes, for building anything: {shape: 'box|ball|cylinder|cone|ring|plate', size: [w, h, d], color}
    shape(o) {
      const g = new THREE.Group(), [w, h, d] = Array.isArray(o.size) ? o.size : [o.size ?? 1, o.size ?? 1, o.size ?? 1];
      const geo = {box: () => rounded(w, h, d, .06), ball: () => ball(.5), cylinder: () => cyl(.5, .5, 1), cone: () => new THREE.ConeGeometry(.5, 1, 28), ring: () => new THREE.TorusGeometry(.42, .1, 12, 36), plate: () => box(1, 1, 1)}[o.shape ?? 'box']();
      mesh(geo, o.color ?? 'brand', {mat: o.glow ? {glow: true} : undefined, p: [0, h / 2, 0], s: (o.shape ?? 'box') === 'box' ? 1 : [w, h, d]}, g); return g;
    },
  };

  // ---- people: round white head, tiny drawn face, simple body. Original, never a real person ----
  function person(o) {
    const g = new THREE.Group(), body = new THREE.Group(), shirt = o.color ?? 'brand'; g.add(body);
    const leg = x => { const l = new THREE.Group(); l.position.set(x, .78, 0); mesh(cyl(.09, .08, .75), 'ink', {p: [0, -.38, 0]}, l); mesh(rounded(.2, .12, .34, .05), 'white', {p: [0, -.74, .06]}, l); body.add(l); return l; };
    const arm = x => { const a = new THREE.Group(); a.position.set(x, 1.5, 0); mesh(cyl(.07, .065, .62), shirt, {p: [0, -.31, 0]}, a); mesh(ball(.1, 12), 'white', {p: [0, -.66, 0]}, a); body.add(a); return a; };
    const L = leg(-.15), R = leg(.15), AL = arm(-.36), AR = arm(.36);
    mesh(cyl(.27, .33, .85), shirt, {p: [0, 1.2, 0]}, body);
    const head = new THREE.Group(); head.position.set(0, 2.05, 0); body.add(head); mesh(ball(.46, 32), 'white', {}, head);
    for (const x of [-.15, .15]) { const e = mesh(ball(.052, 12), 'ink', {mat: {glow: true}, p: [x, .05, .435], s: [1, 1.5, .5], flat: 1}, head); ticks.push(t => { e.scale.y = (t * 1.1 + (o.pos?.[0] ?? 0)) % 3.1 < .12 ? .2 : 1.5; }); }
    const mood = o.mood ?? 'happy', mouth = mesh(new THREE.TorusGeometry(.11, .02, 8, 20, Math.PI), 'ink', {mat: {glow: true}, p: [0, mood === 'sad' ? -.19 : -.1, .425], r: [0, 0, mood === 'sad' ? 0 : Math.PI], flat: 1}, head);
    if (mood === 'wow') { mouth.geometry = new THREE.TorusGeometry(.06, .025, 8, 20); mouth.position.y = -.17; }
    const item = o.item;
    if (item === 'cap') { mesh(new THREE.SphereGeometry(.48, 24, 12, 0, 6.3, 0, 1.35), shirt, {p: [0, .05, 0]}, head); mesh(cyl(.3, .3, .04), shirt, {p: [0, .17, .42], s: [1, 1, .9]}, head); }
    if (item === 'crown') for (let i = 0; i < 7; i++) { const a = i / 7 * 6.283; mesh(new THREE.ConeGeometry(.09, .28, 8), 'yellow', {p: [Math.sin(a) * .3, .48, Math.cos(a) * .3]}, head); }
    if (item === 'helmet') mesh(ball(.58, 28), 'sky', {mat: {opacity: .28}, flat: 1}, head);
    if (item === 'tie') mesh(new THREE.ConeGeometry(.08, .5, 4), 'red', {p: [0, 1.32, .31], r: [Math.PI, 0, 0]}, body);
    if (item === 'glasses') for (const x of [-.15, .15]) mesh(new THREE.TorusGeometry(.12, .022, 8, 24), 'ink', {p: [x, .05, .44], flat: 1}, head);
    if (item === 'case') mesh(rounded(.5, .36, .14, .05), 'wood', {p: [0, -.85, 0]}, AR);
    if (item === 'phone') mesh(rounded(.18, .34, .04, .03), 'ink', {p: [0, -.75, .08]}, AR);
    const POSE = {stand: [.12, -.12, 0, 0], point: [.12, -2.1, 0, -.4], wave: [.12, -2.7, 0, 0], cheer: [2.7, -2.7, 0, 0], shrug: [1.0, -1.0, -.4, -.4], think: [.12, -.35, 0, -2.2], sit: [.2, -.2, -.6, -.6], walk: [.1, -.1, 0, 0], carry: [.15, -.15, -1.3, -1.3]};
    const p = POSE[o.pose ?? 'stand'], from = v3(o.pos ?? [0, 0, 0]);
    ticks.push(t => {
      const walking = o.walkTo && t > (o.walkAt ?? 0) && t < (o.walkAt ?? 0) + (o.walkFor ?? 2), stride = walking || o.pose === 'walk' ? Math.sin(t * 9) * .6 : 0;
      AL.rotation.set(p[2] - stride * .8, 0, -p[0]); AR.rotation.set(p[3] + stride * .8, 0, -p[1] * -1 * -1);
      if (o.pose === 'wave') AR.rotation.z += Math.sin(t * 9) * .3;
      if (o.pose === 'cheer') body.position.y = Math.abs(Math.sin(t * 5)) * .25;
      if (o.pose === 'sit') { L.rotation.x = R.rotation.x = -1.5; body.position.y = -.05; } else { L.rotation.x = stride; R.rotation.x = -stride; }
      if (o.pose === 'think') head.rotation.z = .12;
      head.rotation.y = Math.sin(t * .8 + from.x) * .12; body.scale.y = 1 + Math.sin(t * 2.4 + from.x) * .008;
      if (o.walkTo) { const q = smooth((t - (o.walkAt ?? 0)) / (o.walkFor ?? 2)), to = v3(o.walkTo); g.position.lerpVectors(from, to, q); if (walking) g.rotation.y = Math.atan2(to.x - from.x, to.z - from.z); }
    });
    return g;
  }

  // ---- entrances and idle motion ----
  function place(o, g) {
    const holder = new THREE.Group(); holder.add(g); holder.position.set(...(o.pos ?? [0, 0, 0])); g.position.set(0, 0, 0);
    if (o.walkTo) holder.position.set(0, 0, 0);
    if (o.rot) holder.rotation.set(...(Array.isArray(o.rot) ? o.rot : [0, o.rot, 0]).map(d => d * Math.PI / 180));
    const k = o.scale ?? 1, y0 = holder.position.y, at = o.at ?? -1, anim = o.anim ?? 'pop', out = o.out ?? 1e9; scene.add(holder);
    ticks.push(t => {
      holder.visible = t >= at && t < out + .25;
      const p = clamp((t - at) / (anim === 'grow' ? .9 : .42)); let s = 1;
      if (at >= 0 && anim === 'pop') s = Math.max(.001, back(p));
      if (at >= 0 && anim === 'drop') { const q = 1 - (1 - p) ** 2; holder.position.y = y0 + 7 * (1 - smooth(clamp(p * 1.3))); s = 1; holder.scale.y = k * (1 - .18 * Math.sin(Math.PI * clamp((q - .7) / .3))); }
      if (at >= 0 && anim === 'grow') { holder.scale.set(k, k * Math.max(.001, back(p)), k); } else if (anim !== 'drop') holder.scale.setScalar(k * s * (t > out ? Math.max(.001, 1 - (t - out) / .25) : 1)); else holder.scale.x = holder.scale.z = k;
      if (at >= 0 && anim === 'slide') holder.position.x = (o.pos?.[0] ?? 0) - 9 * (1 - smooth(p));
      if (o.spin) holder.rotation.y = (o.rot && !Array.isArray(o.rot) ? o.rot * Math.PI / 180 : 0) + t * o.spin;
      if (o.float) holder.position.y = y0 + Math.sin(t * 1.6 + (o.pos?.[0] ?? 0)) * o.float;
      if (o.moveTo) { const q = smooth((t - (o.moveAt ?? 0)) / (o.moveFor ?? 1.5)); holder.position.lerpVectors(v3(o.pos), v3(o.moveTo), q); }
      if (o.growTo) { const q = smooth((t - (o.growAt ?? 0)) / (o.growFor ?? 1)); holder.scale.setScalar(k * lerp(1, o.growTo, q)); }
    });
    return holder;
  }

  // ---- sets ----
  const night = SPEC.time === 'night', dusk = SPEC.time === 'dusk';
  const SKY = night ? ['#0b1030', '#2a2f6b'] : dusk ? ['#5b4bb0', '#ff9f78'] : ['#4a9cf2', '#cdeaff'];
  function sky(a, b) { const c = document.createElement('canvas'); c.width = 4; c.height = 512; const g = c.getContext('2d'), q = g.createLinearGradient(0, 0, 0, 512); q.addColorStop(0, a); q.addColorStop(1, b); g.fillStyle = q; g.fillRect(0, 0, 4, 512); const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; scene.background = t; }
  function ground(c, size = 260) { const m = mesh(new THREE.PlaneGeometry(size, size), c, {r: [-Math.PI / 2, 0, 0], flat: 1}, scene); return m; }
  function stars(n = 420) { const p = []; for (let i = 0; i < n; i++) { const a = rnd(0, 6.283), b = rnd(-.2, 1), r = 150; p.push(Math.cos(a) * Math.sqrt(1 - b * b) * r, b * r, Math.sin(a) * Math.sqrt(1 - b * b) * r); } const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(p, 3)); scene.add(new THREE.Points(g, new THREE.PointsMaterial({color: '#ffffff', size: .7}))); }
  const add = (model, o) => { const g = MODELS[model](o); g.position.set(...(o.pos ?? [0, 0, 0])); if (o.rot) g.rotation.y = o.rot * Math.PI / 180; if (o.scale) g.scale.setScalar(o.scale); scene.add(g); return g; };
  const PAINT = ['blue', 'teal', 'purple', 'orange', 'pink', 'yellow', 'brand'];
  const SETS = {
    city() {
      sky(...SKY); ground(night ? '#2b3350' : '#7fcf83'); scene.fog = new THREE.Fog(SKY[1], 45, 130);
      mesh(box(7, .04, 200), night ? '#1b2036' : '#59617a', {p: [0, .02, 0], flat: 1}, scene); for (let z = -90; z < 40; z += 4) mesh(box(.16, .05, 1.8), 'white', {p: [0, .04, z], flat: 1}, scene);
      const clear = SPEC.clear ?? 5.5;
      for (let z = 8; z > -70; z -= 6.5) for (const side of [-1, 1]) for (const lane of [0, 1]) { const w = rnd(2.8, 4.4), h = rnd(4, 9) + lane * rnd(4, 9); add('tower', {w, h, color: PAINT[Math.floor(rnd(0, 6.99))], pos: [side * (clear + 2.5 + lane * 6.4 + rnd(0, .8)), 0, z + rnd(-1, 1)]}); }
      for (let z = 10; z > -50; z -= 5) for (const s of [-1, 1]) add('tree', {h: rnd(1.3, 2), pos: [s * 4.4, 0, z]});
      if (!night) for (let i = 0; i < 9; i++) add('cloud', {pos: [rnd(-34, 34), rnd(17, 30), rnd(-70, -30)], scale: rnd(1.4, 3)}); else stars();
    },
    street() {
      sky(...(night ? SKY : ['#8fb6d9', '#e7eef5'])); ground(night ? '#262b38' : '#b8bec8'); scene.fog = new THREE.Fog(night ? SKY[1] : '#dfe8f0', 30, 80);
      mesh(box(60, .05, 7), '#3b4150', {p: [0, .02, -7.5], flat: 1}, scene); for (let x = -28; x < 28; x += 3) mesh(box(1.5, .06, .16), 'white', {p: [x, .04, -7.5], flat: 1}, scene); for (let i = 0; i < 7; i++) mesh(box(.55, .06, 6.4), 'white', {p: [-3.4 + i * 1.1, .05, -7.5], flat: 1}, scene);
      for (let x = -26; x < 27; x += 6.3) add('tower', {w: 5.6, h: rnd(9, 19), d: 5, color: ['#39455c', '#2f3a50', '#46536d'][Math.floor(rnd(0, 2.99))], window: 'sky', pos: [x, 0, -16 + rnd(-1, 1)]});
      for (const x of [-7, 7]) { add('lamp', {pos: [x, 0, -3.4]}); add('tree', {h: 2.4, pos: [x * 1.5, 0, -3]}); } mesh(box(3, .5, .9), 'cream', {p: [-5.6, .25, -2.6]}, scene); for (const x of [-6.4, -5.6, -4.8]) mesh(ball(.42, 10), 'green', {p: [x, .7, -2.6]}, scene);
    },
    office() { sky('#dfe8f4', '#f8fbff'); ground('#d9c6ab'); const wall = c => mat(c); mesh(box(24, 11, .3), wall('#cfe0f0'), {p: [0, 5.5, -6]}, scene); mesh(box(.3, 11, 16), wall('#b9cfe4'), {p: [-8, 5.5, 0]}, scene); for (const x of [-4.4, 0, 4.4]) { mesh(box(3.2, 4, .1), 'white', {p: [x, 5, -5.8]}, scene); mesh(box(2.9, 3.7, .12), 'sky', {mat: {glow: true}, p: [x, 5, -5.78]}, scene); } add('tree', {h: 2, pos: [-5.6, 0, -4]}); mesh(cyl(3.6, 3.6, .05), 'brand', {p: [0, .03, 0], flat: 1}, scene); },
    factory() { sky('#3a4256', '#7c879e'); ground('#5b6478'); mesh(box(40, 16, .4), '#475068', {p: [0, 8, -12]}, scene); for (let x = -14; x <= 14; x += 4) mesh(box(.5, 16, .7), '#38405a', {p: [x, 8, -11.6]}, scene); mesh(box(30, .5, 1.8), 'dark', {p: [0, .9, -3]}, scene); mesh(box(30, .08, 1.6), 'grey', {p: [0, 1.2, -3]}, scene); for (let i = 0; i < 9; i++) { const c = MODELS.crate({s: .9}); scene.add(c); ticks.push(t => c.position.set(((i * 3.4 + t * 1.6 + 200) % 30) - 15, 1.24, -3)); } for (const x of [-6, 6]) add('gear', {pos: [x, 4, -11], scale: 2, dir: Math.sign(x)}); },
    stage() { sky('#0c0f1c', '#1c2340'); ground('#141a2e'); mesh(cyl(5, 5.4, .5, 64), 'brand', {p: [0, -.24, 0]}, scene); for (const x of [-4, 4]) { const b = mesh(new THREE.ConeGeometry(2.4, 13, 32, 1, true), 'white', {mat: {glow: true, opacity: .1}, p: [x * .6, 6.3, -1], r: [0, 0, x * .06], flat: 1}, scene); b.material.side = THREE.DoubleSide; ticks.push(t => { b.rotation.z = x * .06 + Math.sin(t * .9 + x) * .06; }); } for (let i = 0; i < 26; i++) mesh(ball(.42, 12), 'dark', {p: [-9 + (i % 13) * 1.5, .2, 7 + Math.floor(i / 13) * 1.4]}, scene); },
    space() { scene.background = col('#060918'); stars(700); add('globe', {pos: [-9, -3, -26], r: 6, color: 'brandLight'}); mesh(ball(2.2, 32), 'orange', {p: [9, 9, -34]}, scene); mesh(new THREE.TorusGeometry(3.4, .22, 8, 60), 'cream', {p: [9, 9, -34], r: [1.2, .3, 0]}, scene); },
    moon() { scene.background = col('#080b1c'); stars(600); ground('#b9bfce'); for (let i = 0; i < 26; i++) { const r = rnd(.5, 2), x = rnd(-22, 22), z = rnd(-32, 2); if (Math.hypot(x, z) < 4) continue; mesh(new THREE.TorusGeometry(r, r * .2, 10, 30), '#a4abbd', {p: [x, .02, z], r: [Math.PI / 2, 0, 0], flat: 1}, scene); } mesh(ball(5, 36), 'blue', {p: [8, 15, -48]}, scene); mesh(ball(5.05, 9), 'green', {mat: {opacity: .5}, p: [8, 15, -48]}, scene); },
    studio() { const c = SPEC.backdrop ?? 'cream'; scene.background = col(c); ground(c); scene.fog = new THREE.Fog(col(c), 16, 40); },
  };
  (SETS[SPEC.set ?? 'studio'] ?? (() => { throw new Error(`unknown set ${SPEC.set}`); }))();

  const dark = ['space', 'moon', 'stage'].includes(SPEC.set) || night;
  scene.add(new THREE.HemisphereLight(dark ? '#8fa2ff' : '#ffffff', dark ? '#20233f' : '#b9a98f', dark ? 1.3 : 1.9));
  const sun = new THREE.DirectionalLight(dusk ? '#ffd0a0' : '#fff6e6', dark ? 2 : 2.4), focus = v3(SPEC.focus ?? [0, 1.6, 0]);
  sun.position.copy(focus).add(new THREE.Vector3(7, 14, 9)); sun.target.position.copy(focus); sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048);
  Object.assign(sun.shadow.camera, {left: -16, right: 16, top: 18, bottom: -12, near: 1, far: 60}); sun.shadow.bias = -.0006; sun.shadow.normalBias = .03; scene.add(sun, sun.target);

  for (const o of SPEC.props ?? []) { const name = o.model ?? 'shape'; if (!MODELS[name]) throw new Error(`unknown model ${name}`); place(o, MODELS[name](o)); }
  for (const o of SPEC.people ?? []) place({anim: 'pop', ...o}, person(o));

  // ---- events: coins, confetti, smoke, shake ----
  const shakes = [];
  for (const e of SPEC.events ?? []) {
    const at = e.at ?? 0, pos = e.pos ?? [0, 0, 0];
    if (e.type === 'shake') { shakes.push({at, dur: e.dur ?? .5, k: e.k ?? .14}); continue; }
    const n = e.n ?? (e.type === 'smoke' ? 18 : 60);
    for (let i = 0; i < n; i++) {
      const c = e.type === 'coins' ? 'yellow' : e.type === 'smoke' ? 'white' : PAINT[i % PAINT.length];
      const m = mesh(e.type === 'coins' ? cyl(.24, .24, .07, 14) : e.type === 'smoke' ? ball(.5, 10) : box(.2, .03, .13), c, {flat: 1}, scene);
      const d = rnd(0, e.type === 'confetti' ? .1 : e.dur ?? 1.6), x = rnd(-3.4, 3.4), z = rnd(-2.4, 1.4), h = rnd(7, 10), a = rnd(0, 6.283), v = rnd(3, 7);
      ticks.push(t => {
        const q = t - at - d; m.visible = q > 0; if (q <= 0) return;
        if (e.type === 'smoke') { m.position.set(pos[0] + Math.cos(a) * q * 1.8, pos[1] + .4 + q * 1.1, pos[2] + Math.sin(a) * q * 1.8); m.scale.setScalar(Math.max(.001, (.5 + q) * (1 - q / 1.6))); m.visible = q < 1.6; return; }
        if (e.type === 'coins') m.position.set(pos[0] + x, Math.max(pos[1] + .05, pos[1] + h - 5 * q * q), pos[2] + z);
        else m.position.set(pos[0] + Math.cos(a) * v * .5 * q, Math.max(.04, pos[1] + 2 + v * q - 4.6 * q * q), pos[2] + Math.sin(a) * v * .3 * q);
        if (m.position.y > pos[1] + .06) m.rotation.set(q * 5 + a, q * 3, a);
      });
    }
  }

  // ---- camera: a named move around `focus`, or keys [{at, pos, look}] ----
  const f = focus, D = SPEC.distance ?? (SPEC.wide ?? 6.5) / 2 / (Math.tan((SPEC.fov ?? 38) * Math.PI / 360) * W / H); // `wide`: metres visible across the frame at `focus`
  const MOVES = {
    'push-in': [[0, .25, 1.12], [0, .16, .84]], 'pull-back': [[0, .14, .7], [0, .3, 1.35]], 'orbit': [[-.55, .25, 1], [.45, .25, 1]], 'crane-up': [[0, -.08, 1], [.12, .75, 1.15]],
    'crane-down': [[.1, .85, 1.2], [0, .12, .95]], 'low-hero': [[-.2, -.1, .95], [.12, -.1, .82]], 'track': [[-.45, .15, .95], [-.05, .15, .95]], 'fly-in': [[.3, .8, 3], [0, .18, .95]], 'hold': [[0, .2, 1], [.03, .2, .985]],
  };
  const around = ([yaw, lift, k]) => new THREE.Vector3(f.x + Math.sin(yaw) * D * k, Math.max(.35, f.y + lift * D), f.z + Math.cos(yaw) * D * k);
  let keys = Array.isArray(SPEC.camera) ? SPEC.camera.map(k => ({at: k.at, pos: v3(k.pos), look: v3(k.look ?? [f.x, f.y, f.z])})) : null;
  if (!keys) { const m = MOVES[SPEC.camera ?? 'push-in']; if (!m) throw new Error(`unknown camera ${SPEC.camera}`); keys = [{at: 0, pos: around(m[0]), look: f.clone()}, {at: T, pos: around(m[1]), look: f.clone()}]; }
  const look = new THREE.Vector3();
  function draw(t) {
    for (const k of ticks) k(t);
    let i = 0; while (i < keys.length - 2 && t >= keys[i + 1].at) i++;
    const a = keys[i], b = keys[Math.min(i + 1, keys.length - 1)], raw = clamp((t - a.at) / Math.max(.01, b.at - a.at)), p = keys.length > 2 ? smooth(raw) : lerp(raw, smooth(raw), .5);
    camera.position.lerpVectors(a.pos, b.pos, p); look.lerpVectors(a.look, b.look, p);
    for (const s of shakes) { const q = (t - s.at) / s.dur; if (q > 0 && q < 1) { camera.position.x += Math.sin(t * 71) * s.k * (1 - q); camera.position.y += Math.cos(t * 83) * s.k * (1 - q); } }
    camera.lookAt(look); renderer.render(scene, camera);
  }
  window.drawWorld = draw;
  // HyperFrames seeks this paused timeline; the world draws from its time.
  const state = {t: 0}, tl = gsap.timeline({paused: true});
  tl.to(state, {t: T, duration: T, ease: 'none', onUpdate: () => draw(state.t)}, 0);
  window.__timelines = window.__timelines || {}; window.__timelines.main = tl;
  document.fonts.load('900 60px Archivo').then(() => draw(state.t));
  draw(0);
})();

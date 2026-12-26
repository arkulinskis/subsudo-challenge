/* ss-bag.js: the heavy bag in the dim gym (first screen and the member's gym). Loads after nd-stage.js; three.js itself
   only when the scene is near the screen.

     var b = SS.bag(root, { look: 'black', belts: ['Montréal'], wide: true })
     b.punch('L', 0.8)          a left hand at 80% strength     b.replay(events, secs)   throws a stored punch log at it
     b.setLook('gold')          b.setBelts([...])               b.destroy()

   root holds [data-stage] (with its still picture), and optionally [data-count], [data-speed], [data-hand="L"|"R"] buttons.
   A click or tap punches where it lands (left half = left hand), a drag pushes the bag, F and J or the arrow keys punch
   too. The bag is a real pendulum (1.45 m under the beam) with its own tilt and twist, so it keeps its weight. "Bag speed" is the bag's own
   speed: it says nothing about yours, and nothing here is counted or saved. Never shown during a recorded round. */
(function () {
  'use strict';
  var SS = window.SS = window.SS || {};
  SS.BAGS = { black: ['#1b1b1d', '#FFE500'], yellow: ['#E8CF00', '#111111'], tan: ['#a4642f', '#2b1a0d'], red: ['#b8241b', '#111111'], chalk: ['#e6e2d8', '#111111'], gold: ['#b98a2a', '#1a1208'] };
  var ARM = 1.45;   // beam to the middle of the bag, metres

  SS.bag = function (root, opts) {
    opts = opts || {};
    var stage = root.querySelector('[data-stage]'), nEl = root.querySelector('[data-count]'), vEl = root.querySelector('[data-speed]');
    var n = 0, top = 0, look = SS.BAGS[opts.look] ? opts.look : 'black', belts = opts.belts || [], dead = false, W = null, timers = [];
    var calm = function () { return matchMedia('(prefers-reduced-motion: reduce)').matches; };
    // the pendulum: a = swing (forward/back, sideways), w = its speed, t = the bag's tilt under the ring, s = twist
    var P = { ax: 0, az: 0, wx: 0, wz: 0, tx: 0, tz: 0, ux: 0, uz: 0, s: 0, ws: 0, dent: 0, dx: 0, dy: 1.3 };
    var glove = { L: { k: 9, x: 0, y: 1.3 }, R: { k: 9, x: 0, y: 1.3 } };

    function show() {
      if (nEl) nEl.textContent = n;
      if (vEl) vEl.textContent = top.toFixed(1);
    }
    function punch(hand, strength, x, y, quiet) {
      strength = Math.max(0.25, Math.min(1.4, strength || 0.75));
      if (x == null) { x = (hand === 'L' ? -0.06 : 0.06) + (Math.random() - 0.5) * 0.06; y = 1.32 + (Math.random() - 0.5) * 0.24; }
      var g = glove[hand]; g.k = 0; g.x = x; g.y = y; g.f = strength;
      n++; stage.setAttribute('data-last', hand);
      if (calm()) land(g); else g.due = true;
      if (!quiet) { SS.unlockAudio(); }
      if (opts.onPunch) opts.onPunch(n);
      show();
    }
    function land(g) {
      var f = g.f; g.due = false;
      P.wx -= f * 0.95; P.wz += -g.x * f * 2.4; P.ux -= f * (g.y - 1.3) * 6; P.uz += g.x * f * 3; P.ws += g.x * f * 34;
      P.dent = Math.min(1, 0.45 + f * 0.5); P.dx = g.x; P.dy = g.y;
      top = Math.hypot(P.wx, P.wz) * ARM; show();
      SS.thud(f * 9, false);
      if (h && calm()) h.redraw();
    }
    function step(dt) {
      var k = 9.81 / ARM, m = 4, d = dt / m, i;
      for (i = 0; i < m; i++) {
        var bx = -k * Math.sin(P.ax) - 0.42 * P.wx, bz = -k * Math.sin(P.az) - 0.42 * P.wz;
        P.wx += bx * d; P.wz += bz * d; P.ax += P.wx * d; P.az += P.wz * d;
        P.ux += (-44 * P.tx - 2.6 * P.ux - bx * 0.35) * d; P.uz += (-44 * P.tz - 2.6 * P.uz - bz * 0.35) * d; P.tx += P.ux * d; P.tz += P.uz * d;
        P.ws += (-3.2 * P.s - 1.0 * P.ws) * d; P.s += P.ws * d;
      }
      P.dent *= Math.exp(-dt * 13);
      if (Math.abs(P.ax) > 0.75) { P.ax = Math.sign(P.ax) * 0.75; P.wx *= 0.5; }
    }

    /* ------------------------------------------------------------ the picture */
    function build(ctx) {
      var T = ctx.THREE, S = ctx.scene, cam = ctx.camera, R = ctx.renderer;
      R.shadowMap.enabled = true; R.shadowMap.type = T.PCFSoftShadowMap; R.toneMapping = T.ACESFilmicToneMapping; R.toneMappingExposure = 1.15;
      var mat = function (c, r, m) { return new T.MeshStandardMaterial({ color: c, roughness: r == null ? 0.8 : r, metalness: m || 0 }); };
      var mesh = function (g, m, x, y, z, p) { var o = new T.Mesh(g, m); o.position.set(x || 0, y || 0, z || 0); (p || S).add(o); return o; };

      var wallTex = canvasTex(T, 1024, 512, function (g, w, hh) {
        g.fillStyle = '#ffffff'; g.fillRect(0, 0, w, hh);
        for (var r = 0; r < 16; r++) for (var c = -1; c < 17; c++) {
          var v = 205 + Math.floor(Math.random() * 45); g.fillStyle = 'rgb(' + v + ',' + v + ',' + v + ')';
          g.fillRect(c * 64 + (r % 2 ? 32 : 0) + 2, r * 32 + 2, 60, 28);
        }
      });
      wallTex.wrapS = wallTex.wrapT = T.RepeatWrapping; wallTex.repeat.set(3, 1.6);
      var wallM = new T.MeshStandardMaterial({ map: wallTex, roughness: 0.95 }), floorM = mat('#333', 0.9);
      var wall = mesh(new T.PlaneGeometry(16, 5), wallM, 0, 2.3, -2.6); wall.receiveShadow = true;
      var floor = mesh(new T.PlaneGeometry(16, 12), floorM, 0, 0, 1); floor.rotation.x = -Math.PI / 2; floor.receiveShadow = true;
      // one painted band with the gym's name
      var band = mesh(new T.PlaneGeometry(16, 0.62), new T.MeshStandardMaterial({ roughness: 0.9, map: canvasTex(T, 3560, 138, function (g, w, hh) {
        g.fillStyle = '#FFE500'; g.fillRect(0, 0, w, hh); g.fillStyle = '#0a0a0a'; g.font = '400 118px Anton, Impact, sans-serif'; g.textBaseline = 'middle'; g.textAlign = 'center';
        g.fillText('SUBSUDO', w * 0.408, hh * 0.55); g.fillText('SUBSUDO', w * 0.592, hh * 0.55);
      }) }), 0, 0.98, -2.58);
      band.receiveShadow = true;
      // the ring in the corner: two posts and three ropes
      [[-3.3, -1.5], [-1.75, -2.3]].forEach(function (p) { mesh(new T.CylinderGeometry(0.05, 0.05, 1.35, 12), mat('#c22a20', 0.6), p[0], 0.67, p[1]); });
      [0.45, 0.82, 1.18].forEach(function (y, i) {
        var o = mesh(new T.CylinderGeometry(0.022, 0.022, 1.76, 8), mat(['#e8e8e8', '#c22a20', '#e8e8e8'][i], 0.7), -2.52, y, -1.9); o.rotation.set(0, 0.477, Math.PI / 2);
      });
      // beam and lamp
      mesh(new T.BoxGeometry(12, 0.16, 0.2), mat('#1a1a1a', 0.7, 0.4), 0, 2.86, 0);
      var lamp = mesh(new T.ConeGeometry(0.2, 0.17, 24, 1, true), new T.MeshStandardMaterial({ color: '#111', roughness: 0.5, side: T.DoubleSide }), 0.95, 2.66, 0.8);
      mesh(new T.SphereGeometry(0.06, 16, 12), new T.MeshBasicMaterial({ color: '#fff3c9' }), 0.95, 2.6, 0.8);

      var amb = new T.HemisphereLight('#ffffff', '#33302a', 0.7); S.add(amb);
      var spot = new T.SpotLight('#fff0d0', 46, 12, 0.72, 0.55, 1.7); spot.position.set(0.95, 2.62, 0.8); spot.target.position.set(0, 0.9, -0.35); S.add(spot, spot.target);
      spot.castShadow = true; spot.shadow.mapSize.set(ctx.small ? 512 : 1024, ctx.small ? 512 : 1024); spot.shadow.bias = -0.002; spot.shadow.camera.near = 0.4; spot.shadow.camera.far = 7;
      var rim = new T.DirectionalLight('#bcd4ff', 0.9); rim.position.set(-3, 2.4, -1.4); S.add(rim);
      var key = new T.DirectionalLight('#ffffff', 0.55); key.position.set(-1.2, 2, 4); S.add(key);

      // chain and bag hang from one pivot under the beam
      var swing = new T.Group(); swing.position.set(0, 2.78, 0); S.add(swing);
      var steel = mat('#9b9b9b', 0.35, 0.9), linkG = new T.TorusGeometry(0.026, 0.008, 6, 14);
      for (var i = 0; i < 9; i++) { var l = mesh(linkG, steel, 0, -0.03 - i * 0.05, 0, swing); l.scale.y = 1.4; l.rotation.y = i % 2 ? Math.PI / 2 : 0; l.castShadow = true; }
      var hang = new T.Group(); hang.position.y = -0.48; swing.add(hang);
      mesh(new T.TorusGeometry(0.035, 0.009, 8, 18), steel, 0, 0, 0, hang);
      var H = 1.08, RR = 0.185, top0 = -0.36;
      for (i = 0; i < 4; i++) {
        var a = Math.PI / 4 + i * Math.PI / 2, from = new T.Vector3(0, 0, 0), to = new T.Vector3(Math.cos(a) * RR * 0.93, top0 + 0.01, Math.sin(a) * RR * 0.93), dir = to.clone().sub(from);
        var st = mesh(new T.CylinderGeometry(0.008, 0.008, dir.length(), 6), steel, 0, 0, 0, hang); st.position.copy(from.clone().add(to).multiplyScalar(0.5)); st.quaternion.setFromUnitVectors(new T.Vector3(0, 1, 0), dir.normalize()); st.castShadow = true;
      }
      var pts = [[0.001, 0], [RR * 0.9, 0], [RR * 0.985, 0.012], [RR, 0.035]].map(function (p) { return new T.Vector2(p[0], p[1]); });
      for (i = 1; i < 30; i++) pts.push(new T.Vector2(RR * (1 + 0.035 * Math.sin(Math.PI * Math.pow(1 - i / 30, 0.8))), 0.035 + i / 30 * (H - 0.07)));
      pts.push(new T.Vector2(RR, H - 0.035), new T.Vector2(RR * 0.985, H - 0.012), new T.Vector2(RR * 0.9, H), new T.Vector2(0.001, H));
      var bagG = new T.LatheGeometry(pts, 48), base = bagG.attributes.position.array.slice();
      var skinC = document.createElement('canvas'); skinC.width = 1024; skinC.height = 1024;
      var skinT = new T.CanvasTexture(skinC); skinT.colorSpace = T.SRGBColorSpace; skinT.anisotropy = 4;
      var bagM = new T.MeshStandardMaterial({ map: skinT, roughness: 0.48, metalness: 0.02 });
      var bag = mesh(bagG, bagM, 0, top0 - H, 0, hang); bag.castShadow = true; bag.receiveShadow = true; bag.rotation.y = -Math.PI / 2;
      ctx.pickables.push(bag);
      function paint() {
        var g = skinC.getContext('2d'), c = SS.BAGS[look], w = 1024, hh = 1024;
        g.fillStyle = c[0]; g.fillRect(0, 0, w, hh);
        for (var k = 0; k < 2600; k++) { g.fillStyle = Math.random() < 0.5 ? 'rgba(255,255,255,.035)' : 'rgba(0,0,0,.05)'; g.fillRect(Math.random() * w, Math.random() * hh, 2 + Math.random() * 5, 1 + Math.random() * 3); }
        g.fillStyle = c[1]; g.fillRect(0, hh * 0.10, w, 58); g.fillRect(0, hh * 0.83, w, 26);
        g.strokeStyle = 'rgba(0,0,0,.45)'; g.lineWidth = 3; [0.08, 0.17, 0.815, 0.865].forEach(function (y) { g.beginPath(); g.moveTo(0, hh * y); g.lineTo(w, hh * y); g.stroke(); });
        g.strokeStyle = 'rgba(255,255,255,.35)'; g.setLineDash([9, 8]); g.lineWidth = 2; [0.075, 0.175].forEach(function (y) { g.beginPath(); g.moveTo(0, hh * y); g.lineTo(w, hh * y); g.stroke(); }); g.setLineDash([]);
        g.fillStyle = c[1]; g.font = '400 128px Anton, Impact, sans-serif'; g.textAlign = 'center'; g.textBaseline = 'middle';
        [0.25, 0.75].forEach(function (x) { g.save(); g.translate(w * x, hh * 0.52); g.rotate(-Math.PI / 2); g.fillText('SUBSUDO', 0, 0); g.restore(); });
        skinT.needsUpdate = true;
      }
      paint(); if (document.fonts && document.fonts.load) document.fonts.load('400 100px Anton').then(function () { if (!dead) { paint(); if (h) h.redraw(); } }, function () {});

      // gloves: always in one line with the forearm that carries them
      var hands = {};
      ['L', 'R'].forEach(function (k) {
        var g = new T.Group(), m = mat(k === 'L' ? '#FFE500' : '#FF3B30', 0.42);
        var fist = mesh(new T.SphereGeometry(0.098, 28, 20), m, 0, 0, 0, g); fist.scale.set(0.92, 0.98, 1.18);
        var th = mesh(new T.CapsuleGeometry(0.034, 0.07, 6, 12), m, (k === 'L' ? 1 : -1) * 0.08, 0.02, 0.02, g); th.rotation.x = Math.PI / 2;
        mesh(new T.CylinderGeometry(0.066, 0.074, 0.12, 20), mat('#101010', 0.7), 0, 0, 0.145, g).rotation.x = Math.PI / 2;
        mesh(new T.CylinderGeometry(0.05, 0.068, 0.62, 16), mat('#9a7458', 0.75), 0, 0, 0.5, g).rotation.x = Math.PI / 2;
        g.traverse(function (o) { o.castShadow = true; }); g.visible = false; S.add(g); hands[k] = g;
      });

      // belts on the wall: one plate per belt, a bare hook when there is none
      var beltG = new T.Group(); S.add(beltG);
      function hangBelts() {
        while (beltG.children.length) { var o = beltG.children.pop(); o.traverse(function (x) { if (x.geometry) x.geometry.dispose(); if (x.material) x.material.dispose(); }); }
        belts.slice(0, 3).forEach(function (b, j) {
          var g = new T.Group(), x = [-0.8, 0.8, 1.45][j]; g.position.set(x, 1.86, -2.5); beltG.add(g);
          var strap = mesh(new T.TorusGeometry(0.27, 0.045, 8, 30, Math.PI * 1.1), mat(b === 'World' ? '#141414' : '#7c1d16', 0.6), 0, 0.05, 0, g); strap.rotation.z = Math.PI * 0.95; strap.scale.z = 0.4;
          var pl = mesh(new T.CylinderGeometry(0.15, 0.15, 0.03, 28), mat('#d9a42c', 0.25, 0.9), 0, -0.21, 0.04, g); pl.rotation.x = Math.PI / 2;
          mesh(new T.TorusGeometry(0.115, 0.012, 8, 28), mat('#fff0b0', 0.3, 0.8), 0, -0.21, 0.06, g);
        });
      }
      hangBelts();

      function tint() {
        var c = ctx.color('--c-bg', '#fff'), light = (c.r + c.g + c.b) / 3 > 0.4;
        wallM.color.set(light ? '#8d8a84' : '#3c3a38'); floorM.color.set(light ? '#5e5b56' : '#1d1c1b');
        S.background = new T.Color(light ? '#4a4844' : '#121211'); amb.intensity = light ? 1.0 : 0.55; spot.intensity = light ? 40 : 46;
      }
      tint();
      var mo = new MutationObserver(function () { tint(); if (h) h.redraw(); }); mo.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme', 'class'] });

      var v = new T.Vector3(), q = new T.Quaternion(), dented = false;
      function place() {
        swing.rotation.set(P.ax, 0, P.az); hang.rotation.set(P.tx, P.s, P.tz);
        if (P.dent > 0.01 || dented) {   // the leather gives where the glove lands
          var arr = bagG.attributes.position.array, th = Math.atan2(P.dx, 1) , y0 = P.dy - (2.78 - 0.48 + top0 - H), dep = 0.05 * P.dent;
          dented = P.dent > 0.01;
          for (var i = 0; i < arr.length; i += 3) {
            var x = base[i], y = base[i + 1], z = base[i + 2], r = Math.hypot(x, z) || 1, an = Math.atan2(z, x);   // the mesh is turned by -90 degrees: its +x faces the camera
            var da = Math.atan2(Math.sin(an + th + P.s), Math.cos(an + th + P.s)) * RR, k = dented ? dep * Math.exp(-(da * da + (y - y0) * (y - y0)) / 0.013) : 0;
            arr[i] = x - x / r * k; arr[i + 2] = z - z / r * k;
          }
          bagG.attributes.position.needsUpdate = true;
        }
        ['L', 'R'].forEach(function (k) {
          var g = glove[k], o = hands[k], side = k === 'L' ? -1 : 1;
          if (g.k > 0.34) { o.visible = false; return; }
          o.visible = true;
          var out = g.k < 0.09 ? g.k / 0.09 : Math.max(0, 1 - (g.k - 0.13) / 0.2); if (g.k >= 0.09 && g.k <= 0.13) out = 1;
          out = 1 - Math.pow(1 - out, 2);
          var x0 = cam.position.x + side * 0.42, y0 = 0.95, z0 = cam.position.z - 0.55, z1 = RR + 0.09 + Math.min(0, Math.sin(P.ax) * 1.4);
          o.position.set(x0 + (g.x - x0) * out, y0 + (g.y - y0) * out, z0 + (z1 - z0) * out);
          v.set(x0 - g.x, y0 - g.y, z0 - z1).normalize(); q.setFromUnitVectors(new T.Vector3(0, 0, 1), v); o.quaternion.copy(q);
        });
      }
      W = { paint: paint, belts: hangBelts };
      return {
        frame: function (t, dt) {
          if (!calm()) {
            ['L', 'R'].forEach(function (k) { var g = glove[k]; g.k += dt; if (g.due && g.k >= 0.085) land(g); });
            step(dt);
          } else ['L', 'R'].forEach(function (k) { glove[k].k = 9; });
          place();
        },
        resize: function (w, hh) {
          var wide = opts.wide && w / hh > 1.25 && w > 760, tall = w / hh < 0.95;
          cam.fov = tall ? 42 : 36;
          var z = tall ? 3.5 : 3.35, sx = wide ? -Math.min(1.05, 0.55 * w / hh) : 0;
          cam.position.set(0.28, 1.5, z); cam.lookAt(0.02, 1.52, 0);
          cam.setViewOffset(w, hh, wide ? sx / 1.05 * w * 0.235 : 0, 0, w, hh);
          cam.updateProjectionMatrix();
        },
        dispose: function () { mo.disconnect(); W = null; }
      };
    }
    function canvasTex(T, w, hh, f) { var c = document.createElement('canvas'); c.width = w; c.height = hh; f(c.getContext('2d'), w, hh); var t = new T.CanvasTexture(c); t.colorSpace = T.SRGBColorSpace; return t; }

    var h = window.ND ? ND.stage(stage, { build: build, fov: 36, camera: [0.28, 1.5, 3.35], look: [0, 1.5, 0] }) : null;

    /* ------------------------------------------------------------ hands on it */
    var drag = null;
    function centre() {   // where the bag hangs on the screen, in page pixels
      var r = stage.getBoundingClientRect(), wide = opts.wide && r.width / r.height > 1.25 && r.width > 760;
      return { x: r.left + r.width * (wide ? 0.5 + Math.min(1.05, 0.55 * r.width / r.height) / 1.05 * 0.235 : 0.49), y: r.top + r.height * 0.55, r: r };
    }
    function down(e) {
      if (e.target.closest('a,button,input,select,label,summary') || (e.button || 0) > 0) return;
      var c = centre(), dx = (e.clientX - c.x) / c.r.height * 2.1, dy = 1.3 - (e.clientY - c.y) / c.r.height * 2.1;
      drag = { x: e.clientX, y: e.clientY, t: performance.now(), v: 0 };
      punch(dx < 0 ? 'L' : 'R', 0.72 + Math.random() * 0.16, Math.max(-0.12, Math.min(0.12, dx)), Math.max(0.9, Math.min(1.7, dy)));
    }
    function move(e) {
      if (!drag) return;
      var now = performance.now(), dt = Math.max(8, now - drag.t), dx = e.clientX - drag.x, dy = e.clientY - drag.y;
      drag.v = Math.hypot(dx, dy) / dt; P.wz += dx * 0.0032; P.wx += dy * 0.0024;
      drag.x = e.clientX; drag.y = e.clientY; drag.t = now;
    }
    function up() { drag = null; }
    function key(e) {
      if (!e.key || e.repeat || e.ctrlKey || e.metaKey || e.altKey || !stage.isConnected) { if (!stage.isConnected) destroy(); return; }
      if (e.target.closest && e.target.closest('input,textarea,select,[contenteditable],[role="dialog"],.modal')) return;
      if (document.querySelector('.modal.in, .rc-live')) return;
      var k = e.key.toLowerCase(), hand = k === 'f' || k === 'arrowleft' ? 'L' : (k === 'j' || k === 'arrowright' ? 'R' : null);
      if (!hand) return;
      var r = stage.getBoundingClientRect(); if (r.bottom < 60 || r.top > innerHeight - 60) return;
      punch(hand, 0.65 + Math.random() * 0.3);
    }
    function click(e) { var b = e.target.closest('[data-hand]'); if (b) punch(b.getAttribute('data-hand'), 0.65 + Math.random() * 0.3); }
    stage.addEventListener('pointerdown', down); window.addEventListener('pointermove', move); window.addEventListener('pointerup', up); window.addEventListener('pointercancel', up);
    document.addEventListener('keydown', key); root.addEventListener('click', click);
    function stopReplay() { timers.forEach(clearTimeout); timers = []; }
    function destroy() {
      if (dead) return; dead = true; stopReplay(); if (h) h.dispose();
      window.removeEventListener('pointermove', move); window.removeEventListener('pointerup', up); window.removeEventListener('pointercancel', up);
      document.removeEventListener('keydown', key); root.removeEventListener('click', click); stage.removeEventListener('pointerdown', down);
    }
    show();
    return {
      punch: punch, destroy: destroy, state: P, count: function () { return n; },
      setLook: function (l) { look = SS.BAGS[l] ? l : 'black'; if (W) W.paint(); if (h) h.redraw(); },
      setBelts: function (b) { belts = b || []; if (W) W.belts(); if (h) h.redraw(); },
      /* the last round's log thrown at the bag at its real speed; returns false when there is nothing to show */
      replay: function (events, done) {
        stopReplay(); n = 0; show();
        if (!events || !events.length) return false;
        if (calm()) { n = events.filter(function (e) { return e[2] !== 'b'; }).length; show(); if (done) done(); return true; }
        var t0 = events[0][0], last = 0;
        events.forEach(function (e) { last = e[0] - t0; if (e[2] !== 'b') timers.push(setTimeout(function () { punch(e[1], 0.3 + e[3] / 13, null, null, true); }, last)); });
        timers.push(setTimeout(function () { stopReplay(); if (done) done(); }, last + 700));
        return true;
      },
      stopReplay: stopReplay
    };
  };
})();

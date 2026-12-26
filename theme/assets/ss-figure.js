/* ss-figure.js: the coach's figure. One jointed boxer drawn on a small 2D canvas, used by the beginner ladder,
   combinations, the warm-up and the side-by-side replay.

     var f = SS.figure(canvasHost, { stance: 'orthodox', view: 'front', label: '...' })
     f.throwMoves('123', [0, 500, 1000])   play these moves (ms from now; moves as in Coach.py: 1..6, b)
     f.loop('12', 2600)                    the same combination again and again
     f.drill('march')                      a warm-up drill (march, rolls, circles, twist, bends, easy)
     f.hit('L', 'h')                       one punch from a punch log: that hand, that kind
     f.setStance('southpaw') · f.setView('side') · f.stop() · f.destroy()

   Units are metres. Fighter space: x forward (to the opponent), y up, z to the fighter's right, drawn for an orthodox
   fighter; a southpaw is the exact mirror image of that picture, so the lead hand is the right one. Every glove sits on the line from elbow
   to wrist, so a wrist can't bend. Lead glove yellow, rear glove red. With reduced motion only still poses are shown. */
(function () {
  'use strict';
  var SS = window.SS = window.SS || {};
  var UA = 0.29, FA = 0.265, TH = 0.45, SH = 0.45;           // upper arm, forearm, thigh, shin
  function lerp(a, b, k) { return a + (b - a) * k; }
  function mix(a, b, k) { return [lerp(a[0], b[0], k), lerp(a[1], b[1], k), lerp(a[2], b[2], k)]; }
  function sub(a, b) { return [a[0] - b[0], a[1] - b[1], a[2] - b[2]]; }
  function add(a, b, k) { return [a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k]; }
  function dot(a, b) { return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]; }
  function len(a) { return Math.sqrt(dot(a, a)) || 1e-6; }
  function norm(a) { var l = len(a); return [a[0] / l, a[1] / l, a[2] / l]; }
  function ease(k) { k = Math.max(0, Math.min(1, k)); return k * k * (3 - 2 * k); }
  /* middle joint of a two-part limb from a to b, bending towards pole; b is pulled in when out of reach */
  function ik(a, b, l1, l2, pole) {
    var d = sub(b, a), dist = len(d), most = (l1 + l2) * 0.985;
    if (dist > most) { b = add(a, d, most / dist); d = sub(b, a); dist = most; }
    var n = norm(d), k = (l1 * l1 - l2 * l2 + dist * dist) / (2 * dist), h = Math.sqrt(Math.max(0, l1 * l1 - k * k));
    var p = add(pole, n, -dot(pole, n));
    return { mid: add(add(a, n, k), norm(p), h), end: b };
  }

  /* A pose: ph = shoulder turn (0 = square, + = lead shoulder forward), dip, lean, L/R = lead and rear wrist,
     pl/pr = where the elbows point, fl/fr = feet, hl/hr = heels lifted. */
  var GUARD = { ph: 0.62, dip: 0.05, lean: 0.03, L: [0.31, 1.46, -0.09], R: [0.19, 1.47, 0.09], pl: [0.1, -1, -0.45], pr: [-0.1, -1, 0.45],
    fl: [0.22, 0, -0.13], fr: [-0.25, 0, 0.16], hl: 0, hr: 0.03 };
  function pose(o) { var p = {}; for (var k in GUARD) p[k] = GUARD[k]; for (k in o) p[k] = o[k]; return p; }
  /* [milliseconds from the start, pose]: out, a short stay, home again */
  var MOVES = {
    '1': [[150, pose({ ph: 1.0, lean: 0.05, L: [0.80, 1.47, -0.03], pl: [0, -1, -0.3] })]],
    '2': [[170, pose({ ph: -0.72, lean: 0.07, R: [0.78, 1.47, 0.02], pr: [0, -1, 0.35], hr: 0.09 })]],
    '3': [[110, pose({ ph: 0.78, L: [0.26, 1.42, -0.28], pl: [-0.3, -0.35, -1] })],
      [240, pose({ ph: -0.25, lean: 0.05, L: [0.42, 1.48, 0.06], pl: [0.15, 0.05, -1], hl: 0.07 })]],
    '4': [[110, pose({ ph: 0.45, R: [0.12, 1.42, 0.28], pr: [-0.3, -0.35, 1] })],
      [250, pose({ ph: -0.95, lean: 0.06, R: [0.45, 1.48, -0.06], pr: [0.15, 0.05, 1], hr: 0.09 })]],
    '5': [[120, pose({ ph: 0.85, dip: 0.11, L: [0.26, 1.22, -0.15], pl: [-0.7, -1, -0.2] })],
      [250, pose({ ph: 0.2, dip: 0.02, L: [0.44, 1.46, -0.02], pl: [0, -1, -0.1], hl: 0.05 })]],
    '6': [[120, pose({ ph: 0.75, dip: 0.12, R: [0.12, 1.22, 0.16], pr: [-0.7, -1, 0.2] })],
      [260, pose({ ph: -0.6, dip: 0.02, lean: 0.05, R: [0.45, 1.46, 0.02], pr: [0, -1, 0.1], hr: 0.09 })]],
    'b': [[130, pose({ ph: 0.5, dip: 0.09, lean: -0.01, L: [0.21, 1.55, -0.10], R: [0.17, 1.55, 0.10] })]]
  };
  var HOLD = 70, HOME = 240;

  function blend(a, b, k) {
    var o = {};
    for (var n in a) o[n] = Array.isArray(a[n]) ? mix(a[n], b[n], k) : lerp(a[n], b[n], k);
    return o;
  }
  /* one move at time t (ms); null when it is over */
  function moveAt(m, t, from) {
    var keys = MOVES[m], last = keys[keys.length - 1], end = last[0] + HOLD + HOME;
    if (t >= end) return null;
    if (t > last[0] + HOLD) return blend(last[1], GUARD, ease((t - last[0] - HOLD) / HOME));
    if (t >= last[0]) return last[1];
    var a = from, ta = 0;
    for (var i = 0; i < keys.length; i++) {
      if (t < keys[i][0]) return blend(a, keys[i][1], ease((t - ta) / (keys[i][0] - ta)));
      a = keys[i][1]; ta = keys[i][0];
    }
    return a;
  }

  /* warm-up drills: standing square and relaxed, hands low */
  var EASY = pose({ ph: 0, dip: 0, lean: 0, L: [0.12, 0.98, -0.27], R: [0.12, 0.98, 0.27], pl: [-1, -0.2, -0.3], pr: [-1, -0.2, 0.3],
    fl: [0, 0, -0.13], fr: [0, 0, 0.13], hr: 0 });
  function easyPose(o) { var p = {}; for (var k in EASY) p[k] = EASY[k]; for (k in o) p[k] = o[k]; return p; }
  var DRILLS = {
    march: function (t) {
      var s = Math.sin(t * 5.2), l = Math.max(0, s), r = Math.max(0, -s);
      return easyPose({ fl: [0.20 * l, 0.36 * l, -0.12], fr: [0.20 * r, 0.36 * r, 0.12], dip: 0.012 * Math.abs(s),
        L: [0.10 + 0.24 * r, 1.0 + 0.24 * r, -0.25], R: [0.10 + 0.24 * l, 1.0 + 0.24 * l, 0.25] });
    },
    rolls: function (t) { return easyPose({ up: 0.045 * Math.sin(t * 2.6), fwd: 0.045 * Math.cos(t * 2.6) }); },
    circles: function (t) {
      var a = t * 2.2, y = 1.42 + 0.5 * Math.cos(a), x = 0.5 * Math.sin(a);
      return easyPose({ L: [x, y, -0.32], R: [x, y, 0.32], pl: [-0.4, -0.2, -1], pr: [-0.4, -0.2, 1] });
    },
    twist: function (t) {
      var ph = 0.75 * Math.sin(t * 2.2), c = Math.cos(ph), s = Math.sin(ph);
      var at = function (x, z) { return [x * c - z * s, 1.36, x * s + z * c]; };
      return easyPose({ ph: ph, L: at(0.30, -0.10), R: at(0.30, 0.10), pl: [0.1, -0.3, -1], pr: [0.1, -0.3, 1], fl: [0, 0, -0.2], fr: [0, 0, 0.2] });
    },
    bends: function (t) {
      var k = 0.5 - 0.5 * Math.cos(t * 2.4);
      return easyPose({ dip: 0.24 * k, lean: 0.07 * k, L: [0.12 + 0.36 * k, 1.0 + 0.28 * k, -0.2], R: [0.12 + 0.36 * k, 1.0 + 0.28 * k, 0.2], fl: [0.02, 0, -0.18], fr: [0.02, 0, 0.18] });
    },
    guard: function (t) { return pose({ dip: 0.05 + 0.008 * Math.sin(t * 3) }); },
    step: function (t) {
      // front foot first going forward, back foot first going back; feet never cross
      var c = (t % 2.8) / 2.8, f = 0, b = 0;
      var k = function (a, z) { return ease((c - a) / (z - a)); };
      f = k(0.05, 0.18) - k(0.62, 0.75); b = k(0.18, 0.31) - k(0.49, 0.62);
      var m = 0.16 * (f + b) / 2;
      return pose({ shift: m, fl: [0.22 + 0.16 * f, 0, -0.13], fr: [-0.25 + 0.16 * b, 0, 0.16], L: [0.31 + m, 1.46, -0.09], R: [0.19 + m, 1.47, 0.09] });
    }
  };
  SS.DRILLS = Object.keys(DRILLS).concat('easy');

  function skeleton(p) {
    var sx = p.shift || 0, up = p.up || 0, fwd = p.fwd || 0;
    var hipY = 0.90 - p.dip, chestY = 1.40 - p.dip * 1.05, lean = p.lean + sx;
    var hip = [sx - 0.01, hipY, 0], chest = [lean + fwd, chestY + up, 0], neck = [lean + 0.01, chestY + 0.07, 0], head = [lean + 0.035, chestY + 0.215, 0];
    var s = Math.sin(p.ph), c = Math.cos(p.ph), hs = Math.sin(p.ph * 0.6), hc = Math.cos(p.ph * 0.6);
    var shL = [chest[0] + 0.19 * s, chest[1], -0.19 * c], shR = [chest[0] - 0.19 * s, chest[1], 0.19 * c];
    var hpL = [hip[0] + 0.095 * hs, hipY, -0.095 * hc], hpR = [hip[0] - 0.095 * hs, hipY, 0.095 * hc];
    var aL = ik(shL, p.L, UA, FA, p.pl), aR = ik(shR, p.R, UA, FA, p.pr);
    var anL = [p.fl[0], p.fl[1] + 0.08 + p.hl, p.fl[2]], anR = [p.fr[0], p.fr[1] + 0.08 + p.hr, p.fr[2]];
    var lL = ik(hpL, anL, TH, SH, [1, 0, -0.35]), lR = ik(hpR, anR, TH, SH, [1, 0, 0.35]);
    return { hip: hip, chest: chest, neck: neck, head: head, shL: shL, shR: shR, hpL: hpL, hpR: hpR, elL: aL.mid, wrL: aL.end, elR: aR.mid, wrR: aR.end,
      gL: add(aL.end, norm(sub(aL.end, aL.mid)), 0.085), gR: add(aR.end, norm(sub(aR.end, aR.mid)), 0.085),
      knL: lL.mid, anL: lL.end, knR: lR.mid, anR: lR.end,
      toL: [lL.end[0] + 0.13, Math.max(0.03, p.fl[1] + 0.03), lL.end[2] - 0.05], toR: [lR.end[0] + 0.12, Math.max(0.03, p.fr[1] + 0.03), lR.end[2] + 0.07] };
  }
  SS._figureSkeleton = function (m, t) { return skeleton(m ? (moveAt(m, t, GUARD) || GUARD) : GUARD); };   // tests: wrists

  var VIEWS = { side: 1.2, front: 0.3, back: 2.65 };   // the camera's angle around the fighter, 0 = straight ahead of them
  SS.figure = function (host, opts) {
    opts = opts || {};
    var cv = document.createElement('canvas'), g = cv.getContext('2d'), dead = false, raf = 0;
    cv.setAttribute('role', 'img'); cv.setAttribute('aria-label', opts.label || 'A boxer showing the move');
    cv.className = 'sg-fig-cv'; host.innerHTML = ''; host.appendChild(cv);
    var stance = opts.stance || 'orthodox', yaw = VIEWS[opts.view || 'side'], wantYaw = yaw, queue = [], cur = null, curAt = 0, now0 = 0, drill = null, looping = null, base = GUARD;
    var calm = function () { return matchMedia('(prefers-reduced-motion: reduce)').matches; };
    var col = {};
    function colours() {
      var cs = getComputedStyle(document.documentElement), v = function (n, f) { return cs.getPropertyValue(n).trim() || f; };
      var dark = opts.dark;
      col = { line: dark ? '#FFFFFF' : v('--c-ink', '#000'), skin: dark ? '#C9C9C9' : v('--sg-skin', '#C9C9C9'), far: dark ? '#8C8C8C' : v('--sg-skin-far', '#A6A6A6'),
        kit: dark ? '#2B2B2B' : v('--sg-kit', '#1A1A1A'), lead: '#FFE500', rear: '#FF3B30', floor: dark ? 'rgba(255,255,255,.22)' : v('--sg-floor', 'rgba(0,0,0,.14)') };
    }
    function size() {
      var r = host.getBoundingClientRect(), d = Math.min(2, window.devicePixelRatio || 1);
      var w = Math.max(40, r.width), h = Math.max(40, r.height);
      if (cv.width !== Math.round(w * d) || cv.height !== Math.round(h * d)) { cv.width = Math.round(w * d); cv.height = Math.round(h * d); }
    }
    function draw(p) {
      size();
      var W = cv.width, H = cv.height, sc = Math.min(H / 2.02, W / 1.75), cx = W * 0.5, y0 = H * 0.945;
      var m = stance === 'southpaw' ? -1 : 1, cy = Math.cos(yaw), sy = Math.sin(yaw);   // m: the whole picture is mirrored
      g.clearRect(0, 0, W, H);
      // to screen: right = across the camera's view, depth = towards the camera
      var P = function (v) {
        var x = v[0] - 0.12, z = v[2];
        var right = (x * sy - z * cy) * m, depth = x * cy + z * sy;
        var k = 1 + depth * 0.10;
        return { x: cx + right * sc * k, y: y0 - (v[1] * k + depth * -0.05) * sc, d: depth, k: k };
      };
      var s = skeleton(p), q = {}, n;
      for (n in s) q[n] = P(s[n]);
      g.lineCap = g.lineJoin = 'round';
      g.fillStyle = col.floor; g.beginPath(); g.ellipse(cx, y0 - 0.02 * sc, 0.52 * sc, 0.075 * sc, 0, 0, 7); g.fill();
      var parts = [];
      function limb(names, wd, c, shorts) {
        var d = names.reduce(function (a, b) { return a + q[b].d; }, 0) / names.length;
        parts.push({ d: d, f: function () {
          [[wd + 0.034, col.line], [wd, c]].forEach(function (o) {
            g.strokeStyle = o[1]; g.lineWidth = o[0] * sc; g.beginPath(); g.moveTo(q[names[0]].x, q[names[0]].y);
            for (var i = 1; i < names.length; i++) g.lineTo(q[names[i]].x, q[names[i]].y);
            g.stroke();
          });
          if (shorts) { var k = mixP(q[names[0]], q[names[1]], 0.45); g.strokeStyle = col.kit; g.lineWidth = 0.145 * sc; g.beginPath(); g.moveTo(q[names[0]].x, q[names[0]].y); g.lineTo(k.x, k.y); g.stroke(); }
        } });
      }
      function ball(n, r, c, bump, extra) {
        parts.push({ d: q[n].d + bump, f: function () {
          g.beginPath(); g.arc(q[n].x, q[n].y, r * sc * q[n].k, 0, 7); g.fillStyle = c; g.fill(); g.lineWidth = 0.02 * sc; g.strokeStyle = col.line; g.stroke();
          if (extra) extra();
        } });
      }
      var near = function (a, b) { return q[a].d >= q[b].d ? col.skin : col.far; };
      limb(['hpL', 'knL', 'anL'], 0.105, near('hpL', 'hpR'), true); limb(['hpR', 'knR', 'anR'], 0.105, near('hpR', 'hpL'), true);
      limb(['anL', 'toL'], 0.075, col.kit); limb(['anR', 'toR'], 0.075, col.kit);
      parts.push({ d: q.chest.d, f: function () {   // the trunk: shoulders to hips, then the shorts
        [['shL', 'shR', 'hpR', 'hpL', col.skin, 0.12]].forEach(function (b) {
          g.beginPath(); g.moveTo(q[b[0]].x, q[b[0]].y); [1, 2, 3].forEach(function (i) { g.lineTo(q[b[i]].x, q[b[i]].y); }); g.closePath();
          g.lineWidth = (b[5] + 0.034) * sc; g.strokeStyle = col.line; g.stroke(); g.lineWidth = b[5] * sc; g.strokeStyle = b[4]; g.stroke(); g.fillStyle = b[4]; g.fill();
        });
        g.strokeStyle = col.kit; g.lineWidth = 0.15 * sc; g.beginPath(); g.moveTo(q.hpL.x, q.hpL.y); g.lineTo(q.hpR.x, q.hpR.y); g.stroke();
      } });
      limb(['neck', 'head'], 0.08, col.skin);
      ball('head', 0.115, col.skin, 0.02, function () {   // the way they look: a short line towards the opponent
        var f = P(add(s.head, [1, -0.05, 0], 0.115));
        if (f.d > q.head.d - 0.05) { g.beginPath(); g.arc(f.x, f.y, 0.022 * sc, 0, 7); g.fillStyle = col.line; g.fill(); }
      });
      limb(['shL', 'elL', 'wrL'], 0.078, near('shL', 'shR')); limb(['shR', 'elR', 'wrR'], 0.078, near('shR', 'shL'));
      if (!opts.bare && !p.bare) { ball('gL', 0.088, col.lead, 0.03); ball('gR', 0.088, col.rear, 0.03); }
      parts.sort(function (a, b) { return a.d - b.d; }).forEach(function (o) { o.f(); });
    }
    function mixP(a, b, k) { return { x: lerp(a.x, b.x, k), y: lerp(a.y, b.y, k) }; }

    function poseNow(t) {
      if (drill) {
        if (drill === 'easy') { easyLoop(t); } else return DRILLS[drill](t / 1000);
      }
      if (looping && !cur && !queue.length && t >= looping.next) { schedule(looping.moves, looping.gaps, t); looping.next = t + looping.every; }
      while (queue.length && t >= queue[0].t) {
        base = cur ? (moveAt(cur, t - curAt, base) || GUARD) : GUARD;
        cur = queue[0].m; curAt = queue[0].t; queue.shift();
        if (opts.onMove) opts.onMove(cur);
      }
      if (cur) { var p = moveAt(cur, t - curAt, base); if (p) return p; cur = null; base = GUARD; }
      return pose({ dip: 0.05 + 0.006 * Math.sin(t / 330) });
    }
    var easyI = 0;
    function easyLoop(t) { if (!queue.length && !cur) { queue.push({ m: '12'[easyI++ % 2], t: t + 380 }); } }
    function schedule(moves, gaps, from) { for (var i = 0; i < moves.length; i++) queue.push({ m: moves[i], t: from + (gaps ? gaps[i] : i * 460) }); }
    function frame() {
      raf = 0;
      if (dead) return;
      if (!cv.isConnected) return destroy();
      if (!document.hidden && host.offsetParent !== null) {
        yaw += (wantYaw - yaw) * 0.16;
        draw(poseNow(performance.now()));
      }
      raf = requestAnimationFrame(frame);
    }
    function still(m) {   // reduced motion, print: the moment the move arrives
      yaw = wantYaw;
      var k = m && MOVES[m]; draw(k ? k[k.length - 1][1] : (drill && DRILLS[drill] ? DRILLS[drill](0.45) : GUARD));
    }
    var ro = new ResizeObserver(function () { if (calm()) still(shown); });
    var shown = null;
    var mo = new MutationObserver(function () { colours(); if (calm()) still(shown); });
    function wake() { if (dead) return; if (calm()) still(shown); else if (!raf) raf = requestAnimationFrame(frame); }
    function destroy() { dead = true; cancelAnimationFrame(raf); ro.disconnect(); mo.disconnect(); }
    colours(); mo.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme', 'class'] });
    ro.observe(host);
    setTimeout(wake, 0);
    var api = {
      throwMoves: function (moves, gaps) { drill = null; looping = null; queue = []; if (calm()) { shown = moves[moves.length - 1]; still(shown); return; } schedule(moves, gaps, performance.now() + 60); wake(); },
      loop: function (moves, every, gaps) {
        drill = null; queue = []; cur = null; shown = moves ? moves[moves.length - 1] : null;
        looping = moves ? { moves: moves, gaps: gaps || null, every: every || 2600, next: performance.now() + 500 } : null; wake();
      },
      drill: function (d) { looping = null; queue = []; cur = null; drill = d; shown = null; wake(); },
      hit: function (hand, type) {
        var lead = hand === (stance === 'southpaw' ? 'R' : 'L'), m = type === 'b' ? 'b' : { s: lead ? '1' : '2', h: lead ? '3' : '4', u: lead ? '5' : '6' }[type];
        drill = null; looping = null; if (calm()) { shown = m; still(m); return; } queue = [{ m: m, t: performance.now() }]; wake();
      },
      setStance: function (s) { stance = s || 'orthodox'; wake(); }, setView: function (v) { wantYaw = VIEWS[v] || VIEWS.side; wake(); },
      stop: function () { drill = null; looping = null; queue = []; shown = null; wake(); }, destroy: destroy, canvas: cv
    };
    return api;
  };
})();

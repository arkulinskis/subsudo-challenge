/* ss-train.js: everything around a training round (after ss-core.js and ss-figure.js, before ss-motion.js).

     SS.stance() / SS.setStance(s)      left-handed mode: 'orthodox' or 'southpaw', kept in this browser and on the account
     SS.callMoves('12b', seconds)       the caller's voice: our own recordings (calls.mp3) or the device's voice
     SS.scriptPlayer(script)            plays a script's calls against the round's clock (used by SS.recorder)
     SS.warmup(host, {stance, onDone})  six drills, 90 seconds, each one and the whole thing skippable
     SS.rest(host, {secs, onDone, onStop})   the rest between two rounds
     SS.duel(host, {a, b, secs})        two rounds side by side, drawn from their punch logs (no video exists)  */
(function () {
  'use strict';
  var SS = window.SS, esc = UI.esc;

  /* ---------------------------------------------------------------- left-handed mode */
  SS.stance = function () { return UI.store.get('stance', 'orthodox') === 'southpaw' ? 'southpaw' : 'orthodox'; };
  SS.setStance = function (s, quiet) {
    s = s === 'southpaw' ? 'southpaw' : 'orthodox';
    var was = SS.stance(); UI.store.set('stance', s);
    if (!quiet && was !== s && window.SS_HOST && window.SS_HOST.stance) window.SS_HOST.stance(s);
    return s;
  };
  SS.lead = function (s) { return (s || SS.stance()) === 'southpaw' ? 'R' : 'L'; };
  SS.MOVES = { '1': ['lead', 's', 'Jab'], '2': ['rear', 's', 'Cross'], '3': ['lead', 'h', 'Lead hook'], '4': ['rear', 'h', 'Rear hook'],
    '5': ['lead', 'u', 'Lead uppercut'], '6': ['rear', 'u', 'Rear uppercut'], 'b': ['any', 'b', 'Block'] };
  SS.movesText = function (m) { return String(m).split('').map(function (k) { return (SS.MOVES[k] || ['', '', k])[2]; }).join(', '); };

  /* keep a TV or a phone awake; asked again when the tab comes back */
  var wantAwake = false, lock = null;
  function askLock() {
    if (wantAwake && navigator.wakeLock && document.visibilityState === 'visible') navigator.wakeLock.request('screen').then(function (l) { lock = l; if (!wantAwake) l.release(); }, function () {});
  }
  document.addEventListener('visibilitychange', askLock);
  SS.awake = function (on) { wantAwake = !!on; if (on) askLock(); else if (lock) { lock.release(); lock = null; } };

  /* ---------------------------------------------------------------- the caller */
  /* [start, length] in seconds inside calls.mp3 (made on our own computer; the server counts with CLIP_MS too) */
  var CLIPS = { '1': [0, .395], '2': [.515, .51], '3': [1.145, .594], '4': [1.859, .592], '5': [2.571, .742], '6': [3.433, .759], b: [4.312, .556], go: [4.989, .494],
    half: [5.602, .67], ten: [6.392, .835], rest: [7.347, .898], last: [8.365, .775], ready: [9.26, .709], time: [10.089, 1.011], easy: [11.22, 1.218], watch: [12.557, 1.095] };
  var CLIP_MS = { '1': 420, '2': 520, '3': 620, '4': 620, '5': 760, '6': 760, b: 600 };
  var WORDS = { go: 'Go', half: 'Half way', ten: 'Ten seconds', rest: 'Rest', last: 'Last round', ready: 'Get ready', time: 'Time' };
  var buf = null, asked = null;
  SS.caller = function () { var v = UI.store.get('caller', 'coach'); return v === 'device' || v === 'off' ? v : 'coach'; };
  SS.setCaller = function (v) { UI.store.set('caller', v); };
  SS.loadCalls = function () {
    if (asked) return asked;
    var c = SS.audioCtx(true);
    if (!c) return Promise.resolve(null);
    asked = fetch('_/theme/calls.mp3?v=1').then(function (r) { if (!r.ok) throw new Error('calls.mp3 ' + r.status); return r.arrayBuffer(); })
      .then(function (a) { return new Promise(function (ok, no) { c.decodeAudioData(a, ok, no); }); })
      .then(function (b) { buf = b; return b; }).catch(function (e) { console.warn('The device voice calls instead:', e.message); asked = null; return null; });
    return asked;
  };
  function speak(text, rate) {
    if (!window.speechSynthesis) return;
    try { speechSynthesis.cancel(); var u = new SpeechSynthesisUtterance(text); u.lang = 'en-US'; u.rate = rate || 1.25; speechSynthesis.speak(u); } catch (e) {}
  }
  function clip(key, delay) {
    var c = SS.audioCtx(true), k = CLIPS[key];
    if (!c || !buf || !k) return false;
    var s = c.createBufferSource(), g = c.createGain(); s.buffer = buf; g.gain.value = 1.15; s.connect(g); g.connect(c.destination);
    s.start(c.currentTime + Math.max(0, delay || 0), k[0], k[1] + 0.03);
    return true;
  }
  SS.callLog = [];   // tests read what was called and when
  SS.callMoves = function (moves, delay) {
    var how = SS.caller();
    SS.callLog.push([moves, performance.now()]);
    if (how === 'off') return;
    if (window.ArkMusic) { ArkMusic.duck(0.3, 0.1); setTimeout(function () { ArkMusic.duck(1, 0.5); }, 2200); }
    if (how === 'coach' && buf) { var t = delay || 0; moves.split('').forEach(function (m) { clip(m, t); t += (CLIP_MS[m] + 60) / 1000; }); return; }
    speak(moves.split('').map(function (m) { return SS.MOVES[m][2]; }).join(', '), 1.35);
  };
  SS.callWord = function (w) { var how = SS.caller(); if (how === 'off') return; if (how === 'device' || !clip(w)) speak(WORDS[w] || w); };

  /* script = {items: [{t, go, end, moves, say}]}; tick(ms) is called often with the round's clock */
  SS.scriptPlayer = function (script, show) {
    var i = 0, gone = -1, items = script.items || [];
    return {
      tick: function (ms) {
        if (i < items.length && ms >= items[i].t - 60) {
          var it = items[i++];
          if (it.say) SS.callMoves(it.moves, Math.max(0, it.t - ms) / 1000);
          show(it, 'call');
        }
        var cur = i - 1;
        if (cur >= 0 && gone < cur && ms >= items[cur].go - 25) { gone = cur; if (!items[cur].say) SS.beep(true); show(items[cur], 'go'); }
      }
    };
  };

  /* ---------------------------------------------------------------- warm-up (NHS warm-up routine and the pulse raiser and
     mobility parts of England Boxing's coaching handbook, shortened: small, slow, no contact) */
  var DRILLS = [
    ['march', 'March on the spot', 'Knees as high as feels easy. Arms swing along.'],
    ['rolls', 'Shoulder rolls', 'Slow circles, forwards, then backwards.'],
    ['circles', 'Arm circles', 'Big and loose. Smaller if a shoulder complains.'],
    ['twist', 'Turn left and right', 'From the waist, feet stay put. No swinging.'],
    ['bends', 'Knee bends', 'A small dip, heels down, back straight.'],
    ['easy', 'Easy one-twos', 'Half speed. Wrists straight, elbows soft.']];
  SS.WARM_SECS = 15;
  SS.warmStop = 'Stop at once if you feel pain, get dizzy or feel anything in your chest. With a health condition, or after a long break from exercise, ask a doctor before you start.';
  SS.isWarm = function () { return Date.now() - (UI.store.get('warm_at', 0) || 0) < 3 * 3600 * 1000; };
  SS.setWarm = function () { UI.store.set('warm_at', Date.now()); };
  SS.warmup = function (host, opts) {
    opts = opts || {};
    var i = 0, left = SS.WARM_SECS, timer = 0, dead = false, paused = false;
    host.innerHTML = '<div class="sg-warm"><div class="sg-warm-fig" data-fig></div><div class="sg-warm-side">' +
      '<div class="sg-warm-bar" data-bar aria-hidden="true">' + DRILLS.map(function () { return '<i></i>'; }).join('') + '</div>' +
      '<h2 data-name aria-live="polite"></h2><p data-cue></p><div class="sg-warm-n" data-n aria-hidden="true"></div>' +
      '<div class="ui-row"><button type="button" class="ui-btn" data-next>Next one</button><button type="button" class="ui-btn ghost" data-pause>Pause</button>' +
      '<button type="button" class="ui-btn ghost" data-skip>Skip the warm-up</button></div><p class="sg-small">' + SS.warmStop + '</p></div></div>';
    var q = function (s) { return host.querySelector(s); };
    var fig = SS.figure(q('[data-fig]'), { stance: opts.stance || SS.stance(), view: 'side', label: 'A figure showing the warm-up movement' });
    function show() {
      var d = DRILLS[i];
      left = SS.WARM_SECS; q('[data-name]').textContent = d[1]; q('[data-cue]').textContent = d[2]; q('[data-n]').textContent = left;
      fig.setView(d[0] === 'march' || d[0] === 'bends' || d[0] === 'easy' ? 'side' : 'front');
      fig.drill(d[0]);
      host.querySelectorAll('[data-bar] i').forEach(function (b, n) { b.className = n < i ? 'done' : (n === i ? 'on' : ''); });
      if (i === DRILLS.length - 1) q('[data-next]').textContent = 'Done';
    }
    function next() { i++; if (i >= DRILLS.length) return end(true); SS.beep(true); show(); }
    function end(whole) { if (dead) return; destroy(); if (whole) SS.setWarm(); if (opts.onDone) opts.onDone(whole); }
    function destroy() { dead = true; clearInterval(timer); fig.destroy(); host.removeEventListener('click', click); }
    function click(e) {
      if (e.target.closest('[data-next]')) next();
      else if (e.target.closest('[data-skip]')) end(false);
      else if (e.target.closest('[data-pause]')) { paused = !paused; q('[data-pause]').textContent = paused ? 'Go on' : 'Pause'; if (paused) fig.stop(); else fig.drill(DRILLS[i][0]); }
    }
    host.addEventListener('click', click);
    timer = setInterval(function () {
      if (!host.isConnected || !q('[data-n]')) return destroy();
      if (paused || document.hidden) return;
      left--; if (left <= 0) return next();
      q('[data-n]').textContent = left; if (left <= 3) SS.beep(false);
    }, 1000 / SS.timeScale);
    show();
    return { destroy: destroy };
  };

  /* ---------------------------------------------------------------- hold and move: the ladder's sessions that nobody counts */
  SS.hold = function (host, o) {
    var no = 1, left = o.secs, dead = false, t = 0;
    host.innerHTML = '<div class="sg-hold"><div class="sg-warm-fig" data-fig></div><div class="sg-warm-side"><p class="sg-small" data-no></p><div class="sg-warm-n" data-n aria-hidden="true"></div><p class="sg-cue" data-cue aria-live="polite"></p>' +
      '<div class="ui-row"><button type="button" class="ui-btn ghost" data-end>Stop here</button></div></div></div>';
    var q = function (s) { return host.querySelector(s); };
    var fig = SS.figure(q('[data-fig]'), { stance: o.stance || SS.stance(), view: 'side', label: o.title });
    fig.drill(o.move);
    function head() { q('[data-no]').textContent = 'Round ' + no + ' of ' + o.rounds; q('[data-n]').textContent = left; }
    function cue() { var i = Math.min(o.cues.length - 1, Math.floor((o.secs - left) / o.secs * o.cues.length)); if (q('[data-cue]').textContent !== o.cues[i]) q('[data-cue]').textContent = o.cues[i]; }
    function stop() { dead = true; clearInterval(t); fig.destroy(); host.removeEventListener('click', click); }
    function click(e) { if (e.target.closest('[data-end]')) { stop(); o.onStop(); } }
    host.addEventListener('click', click);
    SS.unlockAudio(); SS.bell(1); head(); cue();
    t = setInterval(function () {
      if (!host.isConnected || !q('[data-n]')) return stop();
      if (document.hidden) return;
      left--; if (left <= 0) { SS.bell(2); if (no >= o.rounds) { stop(); return o.onDone(); } no++; left = o.secs; }
      head(); cue();
    }, 1000 / SS.timeScale);
    return { destroy: function () { if (!dead) stop(); } };
  };

  /* ---------------------------------------------------------------- the rest between rounds */
  SS.rest = function (host, opts) {
    var end = performance.now() + opts.secs * 1000 / SS.timeScale, dead = false, said = false, lastB = -1;
    host.innerHTML = '<div class="sg-rest"><p class="sg-rest-h">Rest</p><div class="sg-rest-n" data-n aria-hidden="true"></div><p data-line>' + esc(opts.line || 'Walk around. Slow breaths.') + '</p>' +
      '<div class="ui-row fg-center"><button type="button" class="ui-btn" data-go>Start the next round now</button><button type="button" class="ui-btn ghost" data-end>End here</button></div>' +
      '<p class="sg-small">Dizzy, in pain, or something in your chest? End here. What you did is saved.</p></div>';
    var n = host.querySelector('[data-n]');
    SS.callWord('rest');
    function stop() { dead = true; clearInterval(t); host.removeEventListener('click', click); }
    function click(e) { if (e.target.closest('[data-go]')) { stop(); opts.onDone(); } else if (e.target.closest('[data-end]')) { stop(); opts.onStop(); } }
    host.addEventListener('click', click);
    function tick() {
      if (dead) return; if (!n.isConnected) return stop();
      var left = Math.ceil((end - performance.now()) * SS.timeScale / 1000);
      n.textContent = Math.floor(Math.max(0, left) / 60) + ':' + ('0' + Math.max(0, left) % 60).slice(-2);
      if (left <= 6 && !said) { said = true; SS.callWord('ready'); }
      if (left !== lastB && left <= 3 && left > 0) { lastB = left; SS.beep(false); }
      if (left <= 0) { stop(); opts.onDone(); }
    }
    var t = setInterval(tick, 200); tick();
    return { destroy: stop };
  };

  /* ---------------------------------------------------------------- two rounds side by side
     a, b = {name, sub, events, stance, score}. Everything shown is worked out from the two punch logs. */
  SS.duel = function (host, o) {
    var secs = o.secs, dur = secs * 1000, sides = [o.a, o.b], playing = false, at = 0, last = 0, raf = 0, figs = [], dead = false, idx = [0, 0], rate = 1;
    var calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
    var cum = sides.map(function (s) { return s.events.filter(function (e) { return e[2] !== 'b'; }).map(function (e) { return e[0]; }); });
    var most = Math.max(1, cum[0].length, cum[1].length);
    var W = 600, H = 150, x = function (t) { return t / dur * W; }, y = function (n) { return H - 6 - n / most * (H - 20); };
    function line(c) {
      var d = 'M0 ' + y(0); c.forEach(function (t, i) { d += 'H' + x(t).toFixed(1) + 'V' + y(i + 1).toFixed(1); });
      return d + 'H' + W;
    }
    function fast(s) { return s.events.reduce(function (m, e) { return e[2] === 'b' ? m : Math.max(m, e[3]); }, 0); }
    host.innerHTML = '<div class="sg-duel"><div class="sg-duel-two">' + sides.map(function (s, i) {
      return '<div class="sg-duel-side ' + 'ab'[i] + '"><div class="sg-duel-fig" data-fig></div><div class="sg-duel-n"><b data-n>0</b><span>punches</span></div><h3>' + esc(s.name) + '</h3><p>' + esc(s.sub || '') + '</p></div>';
    }).join('') + '</div>' +
      '<div class="sg-duel-chart"><svg viewBox="0 0 ' + W + ' ' + H + '" preserveAspectRatio="none" aria-hidden="true"><path class="a" d="' + line(cum[0]) + '"/><path class="b" d="' + line(cum[1]) + '"/><line data-head y1="0" y2="' + H + '" x1="0" x2="0"/></svg></div>' +
      '<div class="sg-duel-ctl"><button type="button" class="ui-btn sm" data-play>Play</button><input type="range" min="0" max="' + secs + '" step="0.1" value="0" aria-label="Time in the round"><span data-t>0:00</span>' +
      '<button type="button" class="ui-btn sm ghost" data-rate aria-label="Speed">1x</button></div>' +
      '<p class="sg-small">' + esc(sides[0].name) + ': ' + cum[0].length + ' punches, fastest ' + fast(sides[0]).toFixed(1) + ' m/s. ' + esc(sides[1].name) + ': ' + cum[1].length + ' punches, fastest ' + fast(sides[1]).toFixed(1) +
      ' m/s. The figures replay the punch logs: which hand, which punch and when. No video is kept, so how it looked isn\'t shown.</p></div>';
    var q = function (s) { return host.querySelector(s); }, ns = host.querySelectorAll('[data-n]');
    host.querySelectorAll('[data-fig]').forEach(function (el, i) { figs.push(SS.figure(el, { stance: sides[i].stance || 'orthodox', view: 'side', label: sides[i].name + ', replayed from the punch log' })); });
    function set(t, jump) {
      at = Math.max(0, Math.min(dur, t));
      sides.forEach(function (s, i) {
        if (jump) { idx[i] = 0; while (idx[i] < s.events.length && s.events[idx[i]][0] <= at) idx[i]++; }
        else while (idx[i] < s.events.length && s.events[idx[i]][0] <= at) { figs[i].hit(s.events[idx[i]][1], s.events[idx[i]][2]); idx[i]++; }
        var n = 0; while (n < cum[i].length && cum[i][n] <= at) n++; ns[i].textContent = n;
      });
      var h = q('[data-head]'); h.setAttribute('x1', x(at)); h.setAttribute('x2', x(at));
      var r = q('input'); if (document.activeElement !== r || playing) r.value = at / 1000;
      var s2 = Math.floor(at / 1000); q('[data-t]').textContent = Math.floor(s2 / 60) + ':' + ('0' + s2 % 60).slice(-2);
      r.setAttribute('aria-valuetext', s2 + ' seconds: ' + ns[0].textContent + ' and ' + ns[1].textContent + ' punches');
    }
    function loop(now) {
      if (dead || !playing) return; if (!host.isConnected) return destroy();
      set(at + Math.min(100, now - last) * rate); last = now;
      if (at >= dur) return stop();
      raf = requestAnimationFrame(loop);
    }
    function stop() { playing = false; cancelAnimationFrame(raf); q('[data-play]').textContent = at >= dur ? 'Again' : 'Play'; }
    function play() { if (at >= dur) set(0, true); playing = true; last = performance.now(); q('[data-play]').textContent = 'Pause'; raf = requestAnimationFrame(loop); }
    function click(e) {
      if (e.target.closest('[data-play]')) { if (playing) stop(); else play(); }
      if (e.target.closest('[data-rate]')) { rate = rate === 1 ? 2 : (rate === 2 ? 0.5 : 1); q('[data-rate]').textContent = rate + 'x'; }
    }
    function slide() { if (playing) stop(); set(+q('input').value * 1000, true); }
    host.addEventListener('click', click); q('input').addEventListener('input', slide);
    function destroy() { dead = true; playing = false; cancelAnimationFrame(raf); figs.forEach(function (f) { f.destroy(); }); host.removeEventListener('click', click); }
    set(dur, true); q('[data-play]').textContent = 'Play';   // the whole round first, so the numbers are there without pressing anything
    if (calm) figs.forEach(function (f) { f.stop(); });
    return { destroy: destroy, play: play, set: set };
  };
})();

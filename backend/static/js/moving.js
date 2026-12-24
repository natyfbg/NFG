/* The moving pictures: someone doing an exercise (tools/figures/move.py makes them).
   A picture is a list of shapes, each a ring of points at a few moments of the movement.
   This goes from moment to moment and draws the shapes on a canvas, the farthest first.

   <div data-moving data-color="#c00"><canvas></canvas>
     <script type="application/json">...</script>
     <button data-moving-pause hidden></button></div>

   The app plays the same files (mobile/src/lib/moving.ts): change both. */
(function () {
  var REST = 0.22; // seconds still at either end
  var calm = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  /* Every shape's points at every moment; the file only has what changes in between. */
  function unpack(points) {
    return points.map(function (moments) {
      var last = moments[0].map(function () { return 0; });
      return moments.map(function (step) {
        last = last.map(function (v, i) { return v + (step ? step[i] : 0); });
        return last;
      });
    });
  }

  /* How far along it is after `t` seconds: 0 at the first moment, 1 at the last. */
  function progress(data, t) {
    if (data.round) return (t / data.seconds) % 1;
    var way = data.seconds + REST;
    var at = t % (2 * way);
    var k = Math.min(1, (at % way) / data.seconds);
    k = (1 - Math.cos(Math.PI * k)) / 2;
    return at < way ? k : 1 - k;
  }

  /* How much of four moments in a row makes a spot between the middle two. */
  function mix(data, count, along) {
    var last = data.round ? count : count - 1;
    var x = along * last;
    var i = Math.min(Math.floor(x), last - 1);
    var u = x - i, u2 = u * u, u3 = u2 * u;
    var w = [(2 * u2 - u - u3) / 2, (3 * u3 - 5 * u2 + 2) / 2, (4 * u2 + u - 3 * u3) / 2, (u3 - u2) / 2];
    var of = [i - 1, i, i + 1, i + 2];
    if (data.round) {
      of = of.map(function (k) { return (k + count) % count; });
    } else {
      if (of[0] < 0) { of[0] = 0; w[1] += 2 * w[0]; w[2] -= w[0]; w[0] = 0; }
      if (of[3] > last) { of[3] = last; w[2] += 2 * w[3]; w[1] -= w[3]; w[3] = 0; }
    }
    return { of: of, w: w, near: Math.round(x) % count };
  }

  function trace(ctx, frames, m) {
    var a = frames[m.of[0]], b = frames[m.of[1]], c = frames[m.of[2]], d = frames[m.of[3]];
    var n = a.length, p = new Array(n);
    for (var i = 0; i < n; i++) p[i] = a[i] * m.w[0] + b[i] * m.w[1] + c[i] * m.w[2] + d[i] * m.w[3];
    ctx.beginPath();
    if (n === 3) { ctx.arc(p[0], p[1], p[2], 0, 7); return; }
    ctx.moveTo((p[n - 2] + p[0]) / 2, (p[n - 1] + p[1]) / 2);
    for (i = 0; i < n; i += 2) {
      var j = (i + 2) % n;
      ctx.quadraticCurveTo(p[i], p[i + 1], (p[i] + p[j]) / 2, (p[i + 1] + p[j + 1]) / 2);
    }
  }

  function start(root) {
    var canvas = root.querySelector('canvas');
    var button = root.querySelector('[data-moving-pause]');
    var data = JSON.parse(root.querySelector('script').textContent);
    var ctx = canvas.getContext('2d');
    var shapes = unpack(data.points);
    var count = shapes[0].length;
    var orders = [];
    data.order.forEach(function (o) { orders.push(o || orders[orders.length - 1]); });
    var playing = !calm, seen = true, fresh = calm, time = 0, before = 0, frame = 0;

    function draw() {
      var m = mix(data, count, fresh ? data.still / Math.max(1, count - 1) : progress(data, time));
      ctx.save();
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      ctx.restore();
      ctx.lineWidth = data.halo;
      ctx.lineJoin = 'round';
      orders[m.near].forEach(function (n) {
        var i = n < 0 ? -1 - n : n;
        trace(ctx, shapes[i], m);
        // Whatever is behind it goes, and a little around equipment (n < 0: only that).
        ctx.globalCompositeOperation = 'destination-out';
        ctx.globalAlpha = 1;
        ctx.fill();
        if (n < 0 || data.paint[i] >= data.body) ctx.stroke();
        if (n < 0) return;
        ctx.globalCompositeOperation = 'source-over';
        ctx.globalAlpha = data.paints[data.paint[i]][1];
        ctx.fillStyle = data.paints[data.paint[i]][0] || root.dataset.color;
        ctx.fill();
      });
    }
    function tick(now) {
      frame = 0;
      time += Math.min(0.1, Math.max(0, now - before) / 1000);
      before = now;
      draw();
      run();
    }
    function run() {
      if (playing && seen && !frame) frame = requestAnimationFrame(tick);
    }
    function fit() {
      var sharp = Math.min(2, window.devicePixelRatio || 1);
      var wide = Math.round(canvas.clientWidth * sharp), tall = Math.round(canvas.clientHeight * sharp);
      if (!wide || !tall) return;
      canvas.width = wide;
      canvas.height = tall;
      var k = Math.min(wide / data.size[0], tall / data.size[1]);
      ctx.setTransform(k, 0, 0, k, (wide - data.size[0] * k) / 2, (tall - data.size[1] * k) / 2);
      draw();
    }
    function play(on) {
      playing = on;
      if (on) fresh = false;
      before = performance.now();
      if (button) {
        button.hidden = false;
        button.classList.toggle('is-off', !on);
        button.setAttribute('aria-label', on ? 'Pause the moving picture' : 'Play the moving picture');
      }
      run();
    }
    if (button) button.addEventListener('click', function () { play(!playing); });
    if (window.IntersectionObserver) {
      new IntersectionObserver(function (e) {
        seen = e[e.length - 1].isIntersecting;
        before = performance.now();
        run();
      }).observe(canvas);
    }
    if (window.ResizeObserver) new ResizeObserver(fit).observe(canvas);
    root.showAt = function (t) { play(false); fresh = false; time = t; draw(); }; // for checks
    fit();
    play(playing);
  }

  document.querySelectorAll('[data-moving]').forEach(start);
})();

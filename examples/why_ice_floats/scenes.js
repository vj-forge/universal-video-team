// "Why does ice float?", 20 seconds, without voice: shots start at numbers (seconds).
// Shows how to draw your own things with g and the basic shapes of the engine. Works in every aspect ratio.
const ICE = '#cdefff', SEA = ['#1d7fc4', '#0a2f63'];

// surface of the water at x
const wave = (x, t, a = 9) => (Math.sin(x / W * 14 + t * 1.7) + .5 * Math.sin(x / W * 31 - t * 2.3)) * a * U;
function water(top, t, bottom = H) {
  g.beginPath(); g.moveTo(0, bottom); for (let x = 0; x <= W; x += 12) g.lineTo(x, top + wave(x, t)); g.lineTo(W, bottom); g.closePath();
  g.fillStyle = vgrad(top, bottom, SEA[0], SEA[1]); g.fill();
  g.save(); g.strokeStyle = '#a9e2ffcc'; g.lineWidth = 5 * U; g.beginPath(); for (let x = 0; x <= W; x += 12) g.lineTo(x, top + wave(x, t)); g.stroke(); g.restore();
}
function sky(a, b) { g.fillStyle = vgrad(0, H, a, b); g.fillRect(0, 0, W, H) }
function bubbles(t, top, n = 26) { for (let i = 0; i < n; i++) { const y = H - ((rnd(i) * H + t * (50 + 70 * rnd(i + 40)) * U) % (H - top)); withAlpha(.35, () => circle(rnd(i + 9) * W + Math.sin(t * 2 + i) * 10 * U, y, (3 + 7 * rnd(i + 70)) * U, null, '#dff6ff', 2.5 * U)) } }
const shadowed = (f, blur = 18) => { g.save(); g.shadowColor = '#001228cc'; g.shadowBlur = blur * U; f(); g.restore() };

function iceCube(x, y, s, t) {
  at(x, y, s * U, () => {
    const q = g.createLinearGradient(-90, -90, 90, 90); q.addColorStop(0, '#f4fcff'); q.addColorStop(.5, '#b5e4fa'); q.addColorStop(1, '#7cc4ea');
    withAlpha(.93, () => { box(-95, -95, 190, 190, 34, q, '#ffffff', 5); box(-66, -66, 132, 132, 24, '#ffffff33', '#ffffff66', 3) });
    g.save(); g.lineCap = 'round'; g.strokeStyle = '#ffffffdd'; g.lineWidth = 11; g.beginPath(); g.moveTo(-68, -26); g.lineTo(-68, -54); g.quadraticCurveTo(-68, -68, -54, -68); g.lineTo(-14, -68); g.stroke(); g.restore();
  }, .16 * Math.sin(t * 1.1));
}

// one water molecule: oxygen and two hydrogens
function molecule(x, y, r, a) { at(x, y, 1, () => { for (const s of [-.91, .91]) circle(Math.cos(s) * r * 1.02, Math.sin(s) * r * 1.02, r * .56, '#f5f8ff'); circle(0, 0, r, '#ff5c5c'); circle(-r * .3, -r * .32, r * .26, '#ffffff66') }, a) }

// the points of the ice: hexagons with an empty middle
const HEX = (() => { const p = []; for (let j = -3; j <= 3; j++) for (let i = -4; i <= 4; i++) { const cx = (i + (j & 1) / 2) * Math.sqrt(3), cy = j * 1.5; p.push([cx, cy - .5], [cx, cy + .5]) } return p.sort((a, b) => Math.hypot(...a) - Math.hypot(...b)).slice(0, 42) })();
const LINKS = HEX.flatMap((a, i) => HEX.slice(i + 1).map((b, j) => [i, i + 1 + j]).filter(([m, n]) => Math.abs(Math.hypot(HEX[m][0] - HEX[n][0], HEX[m][1] - HEX[n][1]) - 1) < .02));

function iceberg(x, y, s) {
  const top = [[-250, 0], [-205, -62], [-150, -80], [-108, -150], [-42, -176], [6, -238], [62, -170], [96, -158], [150, -74], [214, -48], [262, 0]];
  const low = [[-250, 0], [262, 0], [352, 86], [330, 190], [368, 276], [286, 396], [238, 520], [120, 610], [34, 742], [-56, 640], [-150, 590], [-214, 452], [-318, 372], [-296, 250], [-356, 150], [-318, 64]];
  const paint = (o, a, b, y0, y1) => poly(o, vgrad(y0, y1, a, b));
  at(x, y, s * U, () => {
    paint(low, '#8fd8f5', '#1f6fb0', 0, 740);
    withAlpha(.35, () => { poly([[-250, 0], [-40, 0], [-90, 250], [-10, 470], [-56, 640], [-150, 590], [-214, 452], [-318, 372], [-296, 250], [-356, 150], [-318, 64]], '#dff6ff'); poly([[130, 0], [262, 0], [352, 86], [330, 190], [368, 276], [230, 330], [180, 170]], '#0d4f8c') });
    paint(top, '#ffffff', '#cfeefc', -238, 0);
    withAlpha(.6, () => { poly([[6, -238], [62, -170], [96, -158], [150, -74], [214, -48], [262, 0], [70, 0], [36, -96]], '#93cdea') });
  });
}
function fish(x, y, s, t, color) { at(x, y, 1, () => { g.scale(s * U, Math.abs(s) * U); const w = Math.sin(t * 9 + x / 90) * 13; poly([[-58, 0], [-104, -34 + w], [-92, w * .6], [-104, 34 + w]], color); g.beginPath(); g.ellipse(0, 0, 68, 34, 0, 0, TAU); g.fillStyle = color; g.fill(); poly([[-14, -30], [16, -56], [26, -26]], color); withAlpha(.35, () => { g.beginPath(); g.ellipse(4, 13, 50, 16, 0, 0, TAU); g.fillStyle = '#ffffff'; g.fill() }); circle(38, -8, 8, '#ffffff'); circle(40, -8, 4.5, '#10131c') }) }

S('c001', [0, (t, d) => {                                        // the question
  sky('#071a3a', '#1b5f9e'); glow(W * .5, H * .28, 620 * U, '#4aa8e8', .5);
  const top = H * (VERTICAL ? .58 : .62), y = k => top - 26 * U + wave(k, t) * 1.4;
  shadowed(() => paragraph('Why does ice float?', W / 2, H * (VERTICAL ? .24 : .22), W * .86, VERTICAL ? 128 : 138, t - .75, { weight: 800 }));
  const cubes = VERTICAL ? [[.5, 1.5, 0]] : [[.5, 1.45, 0], [.24, .85, .18], [.77, 1, .3]];
  const drop = c => { const a = t - .1 - c[2]; return a < .5 ? mix(-H * .5, 0, a < 0 ? 0 : a * a * 4) : 105 * U * Math.exp(-(a - .5) * 2.4) * Math.sin((a - .5) * 6.5) };
  for (const c of cubes) iceCube(W * c[0], y(W * c[0]) + drop(c) + 18 * U * c[1], c[1], t + c[0] * 7);
  withAlpha(.62, () => water(top, t)); bubbles(t, top);
}]);

S('c002', [0, (t, d) => {                                        // the reason: from a crowd to hexagons
  const k = easeInOut((t - 1.9) / 1.5), cx = W / 2, cy = H * (VERTICAL ? .47 : .545), R = (VERTICAL ? 105 : 84) * U;
  sky(blend('#0c3b70', '#0a1f42', k), blend('#0a2f63', '#123a6b', k)); glow(cx, cy, 560 * U, blend('#1d7fc4', '#8fd8f5', k), .45);
  const P = HEX.map((p, i) => { const a = i * 2.39996, r = Math.sqrt(i + .4) * R * .53, j = (1 - k) * 15 * U; return [mix(cx + Math.cos(a) * r + Math.sin(t * 5 + i * 1.9) * j, cx + p[0] * R, k), mix(cy + Math.sin(a) * r + Math.cos(t * 4.3 + i * 2.7) * j, cy + p[1] * R, k)] });
  withAlpha(prog(k, .6, .4) * .8, () => { g.strokeStyle = ICE; g.lineWidth = 6 * U; g.setLineDash([10 * U, 9 * U]); for (const [a, b] of LINKS) { g.beginPath(); g.moveTo(...P[a]); g.lineTo(...P[b]); g.stroke() } });
  P.forEach((p, i) => molecule(p[0], p[1], R * .285, i * 1.7 + (1 - k) * t * (1 + rnd(i)) * 1.6));
  shadowed(() => { withAlpha(1 - prog(t, 1.9, .35), () => caption('Liquid water: packed and restless', cx, H * .1, t - .2, VERTICAL ? 56 : 62)); caption('Ice: held apart, with empty space', cx, H * .1, t - 2.7, VERTICAL ? 56 : 62, { color: ICE }) });
}, 'zoom']);

S('c003', [0, (t, d) => {                                        // same water, more room
  sky('#0a1f42', '#123a6b'); const k = easeInOut((t - .9) / 1), w = Math.min(W * .3, 420 * U), h = 430 * U, x = VERTICAL ? W * .3 : W * .3, base = H * (VERTICAL ? .68 : .8), up = h * mix(1, 1.09, k);
  glow(x, base - h / 2, 460 * U, '#4aa8e8', .4);
  const q = vgrad(base - up, base, blend('#2a94d8', '#f0fbff', k), blend('#1361a0', '#8fd0ee', k)); box(x - w / 2, base - up, w, up, 14 * U, q);
  withAlpha(k * .7, () => { g.strokeStyle = '#ffffff'; g.lineWidth = 3 * U; for (const s of [[.1, .3, .4, .55], [.6, .2, .85, .5], [.35, .7, .7, .9]]) { g.beginPath(); g.moveTo(x - w / 2 + w * s[0], base - up * (1 - s[1])); g.lineTo(x - w / 2 + w * s[2], base - up * (1 - s[3])); g.stroke() } });
  g.save(); g.setLineDash([16 * U, 12 * U]); g.strokeStyle = COLOR.accent; g.lineWidth = 5 * U; g.beginPath(); g.moveTo(x - w * .66, base - h); g.lineTo(x + w * .66, base - h); g.stroke(); g.restore();
  const X = VERTICAL ? W * .7 : W * .68; caption('same water', X, base - h * .98, t - .3, 54, { max: W * .5 }); big('+' + countTo(0, 9, t - 1, .8) + '%', X, base - h * .56, VERTICAL ? 210 : 270, t - .95); caption('more room, same weight', X, base - h * .1, t - 1.7, 46, { max: W * (VERTICAL ? .42 : .52) });
}, 'left']);

S('c004', [0, (t, d) => {                                        // the consequence
  const s = VERTICAL ? 1.12 : .86, top = H * (VERTICAL ? .34 : .275), x = W * (VERTICAL ? .5 : .5), bob = wave(x, t, 5);
  sky('#8fcdf0', '#dff3fc'); for (const [a, b] of [[190, .16], [125, .25], [80, .4]]) withAlpha(b, () => circle(W * .84, H * .11, a * U, '#fff4c4')); circle(W * .84, H * .11, 50 * U, '#fffbe6');
  water(top, t); iceberg(x, top + bob + (1 - easeOut(t / .7)) * 120 * U, s); withAlpha(.22, () => water(top + 5 * U, t + .4)); bubbles(t, top, 18);
  const L = x - (VERTICAL ? 430 : 560) * U, line = (y0, y1, a, c) => { const k = easeOut(a / .5); if (k > 0) { g.save(); g.strokeStyle = c; g.lineWidth = 7 * U; g.lineCap = 'round'; g.beginPath(); g.moveTo(L, y0); g.lineTo(L, mix(y0, y1, k)); g.moveTo(L - 16 * U, y0); g.lineTo(L + 16 * U, y0); if (k === 1) { g.moveTo(L - 16 * U, y1); g.lineTo(L + 16 * U, y1) } g.stroke(); g.restore() } };
  line(top - 6 * U, top - 238 * s * U, t - .6, '#0b3d6e'); line(top + 12 * U, top + 742 * s * U, t - 1.1, COLOR.accent);
  if (VERTICAL) { caption('about 10%', W * .25, top - 330 * U, t - .8, 60, { color: '#0b3d6e' }); shadowed(() => big('90%', W * .5, H * .87, 170, t - 1.3)); shadowed(() => caption('of the ice stays under water', W * .5, H * .945, t - 1.6, 50)) }
  else { caption('about 10%', L - 170 * U, top - 100 * U, t - .8, 60, { color: '#0b3d6e' }); shadowed(() => { big('90%', x + 610 * U, H * .58, 190, t - 1.3); caption('under water', x + 610 * U, H * .58 + 135 * U, t - 1.6, 54) }) }
}, 'up']);

S('c005', [0, (t, d) => {                                        // why it matters
  const top = H * .3; sky('#b9cfe4', '#eef5fb'); for (let i = 0; i < 9; i++) { const x = W * (i + .5) / 9 + (rnd(i) - .5) * 80 * U, h = (110 + 110 * rnd(i + 5)) * U; for (const [a, b] of [[0, 1], [.28, .78], [.55, .55]]) poly([[x, top - h * (.42 + a) - h * .3], [x - h * .34 * b, top - h * a * .7], [x + h * .34 * b, top - h * a * .7]], '#7f9db8') }
  g.fillStyle = vgrad(top, H, SEA[0], '#06224a'); g.fillRect(0, top, W, H); for (let i = 0; i < 4; i++) withAlpha(.10, () => poly([[W * (.1 + i * .25), top], [W * (.22 + i * .25), top], [W * (.1 + i * .25 + .02) + 40 * U * Math.sin(t + i), H], [W * (-.12 + i * .25), H]], '#ffffff'));
  const ice = 74 * U * easeOut(t / 1.2); g.fillStyle = vgrad(top - 14 * U, top + ice, '#ffffff', '#9ad7f2'); g.fillRect(0, top - 14 * U, W, ice + 14 * U);
  withAlpha(.5, () => { g.strokeStyle = '#5fb0d8'; g.lineWidth = 3 * U; for (let i = 0; i < 12; i++) { const x = W * rnd(i + 3); g.beginPath(); g.moveTo(x, top); g.lineTo(x + (rnd(i) - .5) * 90 * U, top + ice * .8); g.stroke() } });
  const swim = (i, y, s, c, v) => { const L = W + 400 * U, x = ((rnd(i) * L + t * v * U) % L + L) % L - 200 * U; fish(x, H * y + Math.sin(t * 1.5 + i) * 14 * U, v > 0 ? s : -s, t, c) };
  swim(1, .84, 1.25, '#ff9d3c', 130); swim(4, .47, .8, '#ffd166', -95); swim(6, .92, .7, '#f4798c', 105); swim(9, .43, .72, '#7fe0c3', 120); bubbles(t, top + ice, 22);
  shadowed(() => { paragraph('So lakes freeze from the top.', W / 2, H * (VERTICAL ? .56 : .585), W * .84, VERTICAL ? 88 : 96, t - .5, { weight: 800 }); caption('And the fish get to stay home.', W / 2, H * (VERTICAL ? .68 : .695), t - 1.6, 56, { color: COLOR.accent }) });
}, 'left']);

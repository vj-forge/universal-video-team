// 2D animation engine. Reads the size of the video and the colors of channel.md (THEME, W and H come from /theme.js).
//
// A scene is a list of shots:   S('c001', [0, (t, d, q) => {...}], ['phrase where this shot starts', (t, d, q) => {...}, 'left']);
//   t = seconds since the shot began    d = length of the shot    q('phrase') = second, inside the shot, when the phrase is said
//   In a video without voice, use numbers instead of phrases: [2.5, (t, d) => {...}]
// Third item, the transition into the shot: left, right, up, zoom, fade, cut
//
// Position everything with W, H and U (U = 1 in a 1080 px wide or tall frame), so a scene survives a change of aspect ratio.
const FPS = 30, PI = Math.PI, TAU = PI * 2, U = Math.min(W, H) / 1080, VERTICAL = H > W;
const screenCanvas = document.getElementById('c');
const newCanvas = () => { const c = document.createElement('canvas'); c.width = W; c.height = H; return c };
let g = screenCanvas.getContext('2d');

// ---------- math and timing
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const prog = (t, start, dur = .5) => clamp((t - start) / dur);                 // 0 to 1, linear
const easeOut = x => 1 - Math.pow(1 - clamp(x), 3);
const easeInOut = x => { x = clamp(x); return x < .5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2 };
const spring = x => { x = clamp(x); return x >= 1 ? 1 : 1 + 2.4 * Math.pow(x - 1, 3) + 1.4 * Math.pow(x - 1, 2) };
const mix = (a, b, x) => a + (b - a) * x;
const rnd = i => { const s = Math.sin(i * 127.1 + 11.7) * 43758.5453; return s - Math.floor(s) };   // same i, same number: every render is identical
const countTo = (a, b, t, d = 1.2) => Math.round(mix(a, b, easeOut(t / d)));
const thousands = (n, sep = ',') => String(n).replace(/\B(?=(\d{3})+(?!\d))/g, sep);

// ---------- colors
const rgb = c => [1, 3, 5].map(i => parseInt(c.slice(i, i + 2), 16));
const blend = (a, b, k) => { const x = rgb(a), y = rgb(b); return '#' + x.map((v, i) => Math.round(mix(v, y[i], k)).toString(16).padStart(2, '0')).join('') };
const isLight = c => { const [r, v, b] = rgb(c); return (r * 299 + v * 587 + b * 114) / 1000 > 140 };
const LIGHT = isLight(THEME.background);
const COLOR = { ...THEME, panel: blend(THEME.background, THEME.primary, .12), muted: blend(THEME.text, THEME.background, .35),
  good: '#2fbf71', bad: '#ef4458', white: '#ffffff', black: '#0b0b0f' };
delete COLOR.font;
// background tones: [base, light 1, light 2, light 3]
const TONES = {
  base: [THEME.background, THEME.primary, THEME.secondary, blend(THEME.primary, THEME.secondary, .5)],
  accent: [THEME.background, THEME.accent, THEME.primary, THEME.secondary],
  calm: [THEME.background, blend(THEME.primary, THEME.background, .5), blend(THEME.secondary, THEME.background, .6), THEME.background],
  alert: [blend(THEME.background, '#3a0508', .5), '#b3202c', THEME.secondary, '#7a1420'],
  plain: [THEME.background, THEME.background, THEME.background, THEME.background],
};

// ---------- drawing state
const withAlpha = (a, f) => { if (a <= .003) return; g.save(); g.globalAlpha *= clamp(a); f(); g.restore() };
const at = (x, y, s, f, r = 0) => { if (s <= .003) return; g.save(); g.translate(x, y); g.rotate(r); g.scale(s, s); f(); g.restore() };
const vgrad = (y0, y1, a, b) => { const q = g.createLinearGradient(0, y0, 0, y1); q.addColorStop(0, a); q.addColorStop(1, b); return q };
const poly = (pts, fill, stroke, l = 6) => { g.beginPath(); pts.forEach(([x, y], i) => i ? g.lineTo(x, y) : g.moveTo(x, y)); g.closePath();
  if (fill) { g.fillStyle = fill; g.fill() } if (stroke) { g.strokeStyle = stroke; g.lineWidth = l; g.lineJoin = 'round'; g.stroke() } };
const box = (x, y, w, h, r, fill, stroke, l = 4) => { g.beginPath(); g.roundRect(x, y, w, h, r); if (fill) { g.fillStyle = fill; g.fill() } if (stroke) { g.strokeStyle = stroke; g.lineWidth = l; g.stroke() } };
const circle = (x, y, r, fill, stroke, l = 4) => { g.beginPath(); g.arc(x, y, Math.max(0, r), 0, TAU); if (fill) { g.fillStyle = fill; g.fill() } if (stroke) { g.strokeStyle = stroke; g.lineWidth = l; g.stroke() } };
function glow(x, y, r, color, a = .6) { const q = g.createRadialGradient(x, y, 0, x, y, r); q.addColorStop(0, color); q.addColorStop(1, color + '00');
  g.save(); g.globalAlpha *= a; if (!LIGHT) g.globalCompositeOperation = 'lighter'; g.fillStyle = q; g.beginPath(); g.arc(x, y, r, 0, TAU); g.fill(); g.restore() }

// ---------- background
function background(tone = 'base', t = 0) {
  const c = TONES[tone]; if (!c) throw new Error('unknown tone "' + tone + '"; use ' + Object.keys(TONES).join(', '));
  g.fillStyle = c[0]; g.fillRect(0, 0, W, H); const R = Math.max(W, H), k = LIGHT ? .28 : .5;
  const blob = (x, y, r, color, a) => { const q = g.createRadialGradient(x, y, 0, x, y, r); q.addColorStop(0, color); q.addColorStop(1, color + '00'); withAlpha(a, () => { g.fillStyle = q; g.fillRect(0, 0, W, H) }) };
  if (tone === 'plain') return;
  blob(W * (.5 + .08 * Math.sin(t * .35)), H * (.48 + .06 * Math.cos(t * .3)), R * .55, c[1], k);
  blob(W * (.86 + .07 * Math.cos(t * .28)), H * .2, R * .45, c[2], k * .8);
  blob(W * .12, H * (.83 + .08 * Math.sin(t * .3)), R * .42, c[3], k * .7);
}
function particles(t, n = 60, color = COLOR.text, a = .5) { for (let i = 0; i < n; i++) { const v = (6 + rnd(i + 50) * 22) * U, x = ((rnd(i) * W - t * v) % W + W) % W, y = rnd(i + 200) * H + Math.sin(t * .5 + i) * 8;
  withAlpha(a * (.25 + .75 * Math.abs(Math.sin(t * (.6 + rnd(i + 9)) + i))), () => circle(x, y, (1.2 + rnd(i + 300) * 2.6) * U, color)) } }
function gridLines(t, step = 90 * U, color = COLOR.text, a = .08) { withAlpha(a, () => { g.strokeStyle = color; g.lineWidth = 2 * U; const o = t * 12 * U % step; g.beginPath();
  for (let x = -step + o; x < W + step; x += step) { g.moveTo(x, 0); g.lineTo(x, H) } for (let y = -step + o; y < H + step; y += step) { g.moveTo(0, y); g.lineTo(W, y) } g.stroke() }) }
function vignette() { const r = Math.hypot(W, H) / 2, q = g.createRadialGradient(W / 2, H / 2, r * .55, W / 2, H / 2, r * 1.1); q.addColorStop(0, '#0000'); q.addColorStop(1, LIGHT ? '#0002' : '#0009'); g.fillStyle = q; g.fillRect(0, 0, W, H) }

// ---------- text. Sizes are in px of a 1080 frame: they are multiplied by U
const FAMILY = (THEME.font ? '"' + THEME.font + '", ' : '') + 'Bahnschrift, "Segoe UI", "Helvetica Neue", Roboto, Arial, sans-serif';
function setFont(size, weight = 700, spacing = 0, family = FAMILY) { g.font = `${weight} ${size}px ${family}`; g.letterSpacing = spacing + 'px'; g.textBaseline = 'middle' }
// fits in 'max' px of width by getting smaller
function text(s, x, y, size, o = {}) { size *= U; const max = o.max || W * .92; setFont(size, o.weight || 700, size * (o.spacing ?? .01), o.family); const w = g.measureText(s).width;
  if (w > max) setFont(size *= max / w, o.weight || 700, size * (o.spacing ?? .01), o.family); g.textAlign = o.align || 'center'; g.fillStyle = o.color || COLOR.text; g.fillText(s, x, y); return size }
function caption(s, x, y, t, size = 40, o = {}) { const k = easeOut(t / .4); withAlpha(k * (o.alpha ?? .92), () => text(s, x, y + (1 - k) * 22 * U, size, { weight: 600, spacing: .06, ...o })) }
function lines(s, width, size, weight = 600) { setFont(size * U, weight); const out = []; let cur = ''; for (const w of s.split(/\s+/)) { const n = cur ? cur + ' ' + w : w; if (cur && g.measureText(n).width > width) { out.push(cur); cur = w } else cur = n } if (cur) out.push(cur); return out }
// text with several lines, centered on y, entering line by line
function paragraph(s, x, y, width, size, t, o = {}) { const ls = lines(s, width, size, o.weight || 600), h = size * U * (o.leading || 1.32); ls.forEach((l, i) => { const k = easeOut((t - i * .12) / .4);
  withAlpha(k, () => text(l, x, y + (i - (ls.length - 1) / 2) * h + (1 - k) * 24 * U, size, { weight: o.weight || 600, spacing: 0, max: width, ...o })) }); return ls.length * h }
// big number or word that lands with a bounce
function big(s, x, y, size, t, color = COLOR.accent, o = {}) { if (t <= 0) return; withAlpha(prog(t, 0, .12), () => at(x, y, spring(t / .45) * (1 + .012 * Math.sin(t * 1.7)), () => { g.shadowColor = LIGHT ? '#0003' : '#000a'; g.shadowBlur = 24 * U; g.shadowOffsetY = 6 * U; text(String(s), 0, 0, size, { color, weight: 800, ...o }) })) }
// small rounded label
function tag(s, x, y, t, color = COLOR.accent, size = 38) { if (t <= 0) return; size *= U; setFont(size, 700, size * .03); const w = g.measureText(s).width, h = size * 1.85, L = w + size * 2.2; x = clamp(x, L / 2 + 30 * U, W - L / 2 - 30 * U);
  withAlpha(prog(t, 0, .1), () => at(x, y + Math.sin(t * 1.5) * 3 * U, spring(t / .4), () => { box(-L / 2, -h / 2, L, h, h / 2, COLOR.panel + 'f0', color, 3.5 * U); circle(-L / 2 + size * .9, 0, size * .15 * (1 + .25 * Math.sin(t * 5)), color); setFont(size, 700, size * .03); g.textAlign = 'left'; g.fillStyle = color; g.fillText(s, -L / 2 + size * 1.35, 2 * U) })) }
const credit = s => withAlpha(.6, () => text(s, W - 24 * U, H - 24 * U, 18, { align: 'right', weight: 400, color: '#ffffff' }));

// ---------- pictures and clips (files of the media/ folder). What is missing is loaded and the frame is drawn again
const cache = new Map(); let pending = [];
function image(u) { const c = cache.get(u); if (c && c.ok) return c.i; if (!c) { const i = new Image(), o = { i, ok: false }; cache.set(u, o);
  o.p = new Promise((r, x) => { i.onload = () => i.decode().then(() => { o.ok = true; r() }, r); i.onerror = () => x(new Error('file not found or unreadable: ' + u)) }); i.src = u } pending.push(cache.get(u).p); return null }
function freeCache() { if (cache.size > 420) { let n = 0; for (const k of cache.keys()) if (k.startsWith('/clip/')) { cache.delete(k); if (++n > 200) break } } }
function cover(i, w, h, z = 1, fx = .5, fy = .5) { const s = Math.max(w / i.width, h / i.height) * z, iw = i.width * s, ih = i.height * s; g.drawImage(i, -iw * fx + (fx - .5) * w, -ih * fy + (fy - .5) * h, iw, ih) }
const move = (o, k) => [mix(o.z0 ?? 1.02, o.z1 ?? 1.18, k), mix(o.x0 ?? .5, o.x1 ?? o.x0 ?? .5, k), mix(o.y0 ?? .5, o.y1 ?? o.y0 ?? .5, k)];
// full-screen picture. z0/z1 = zoom, x0/x1/y0/y1 = focus (0 to 1), dark = 0 to 1 to put text on top
function photo(file, t, d, o = {}) { const i = image('/media/' + file); g.fillStyle = '#000'; g.fillRect(0, 0, W, H); if (!i) return; const k = easeOut(t / .9) * .4 + clamp(t / d) * .6; at(W / 2, H / 2, 1, () => cover(i, W, H, ...move(o, k)));
  if (o.dark) withAlpha(o.dark, () => { g.fillStyle = '#000'; g.fillRect(0, 0, W, H) }); if (o.credit) credit(o.credit) }
const clipFrame = (file, t, o) => image('/clip/' + file + '?n=' + (1 + Math.max(0, Math.floor((Math.max(0, t) * (o.speed || 1) + (o.from || 0)) * FPS))));
// full-screen video, without its sound. from = second where it starts
function clip(file, t, d, o = {}) { const i = clipFrame(file, t, o); g.fillStyle = '#000'; g.fillRect(0, 0, W, H); if (!i) return; at(W / 2, H / 2, 1, () => cover(i, W, H, ...move({ z0: 1, z1: 1, ...o }, clamp(t / d))));
  if (o.dark) withAlpha(o.dark, () => { g.fillStyle = '#000'; g.fillRect(0, 0, W, H) }); if (o.credit) credit(o.credit) }
// picture or clip inside a frame, centered on x, y. style: 'card', 'browser' or 'phone'
function framed(file, x, y, w, h, t, o = {}) { const video = /\.(mp4|mov|webm|m4v|mkv|ogv)$/i.test(file), i = video ? clipFrame(file, t, o) : image('/media/' + file); if (!i) return; const st = o.style || 'card', top = st === 'browser' ? 46 * U : 0, b = (st === 'phone' ? 16 : 6) * U, r = (st === 'phone' ? 54 : 20) * U;
  at(x, y, spring(t / .5), () => { g.save(); g.shadowColor = '#0009'; g.shadowBlur = 50 * U; g.shadowOffsetY = 14 * U; box(-w / 2 - b, -h / 2 - b - top, w + 2 * b, h + 2 * b + top, r, st === 'card' ? COLOR.accent : '#1b1d24'); g.restore();
    if (top) ['#ff5f57', '#febc2e', '#28c840'].forEach((c, n) => circle(-w / 2 + (22 + n * 28) * U, -h / 2 - top / 2, 8 * U, c));
    g.save(); g.beginPath(); g.roundRect(-w / 2, -h / 2, w, h, Math.max(4, r - b)); g.clip(); cover(i, w, h, ...move({ z0: 1, z1: 1.06, ...o }, clamp(t / 6))); g.restore() }, o.rot || 0) }
// attention ring and pointer for tutorials: x, y in the frame
function focusRing(x, y, r, t, color = COLOR.accent) { if (t <= 0) return; const k = easeOut(t / .35); withAlpha(k, () => { circle(x, y, mix(r * 2.2, r, k) * (1 + .03 * Math.sin(t * 6)), null, color, 7 * U) }) }
function cursor(x, y, t, click = -1) { const k = click >= 0 ? prog(t, click, .5) : 0; if (k > 0 && k < 1) withAlpha(1 - k, () => circle(x, y, 60 * U * k, null, COLOR.accent, 6 * U)); at(x, y, U * (k > 0 && k < .3 ? .85 : 1), () => { g.shadowColor = '#0008'; g.shadowBlur = 10; poly([[0, 0], [0, 50], [13, 39], [22, 59], [32, 54], [23, 35], [40, 34]], '#fff', '#111', 3) }) }

// ---------- information
function bar(x, y, w, h, k, color = COLOR.primary, o = {}) { if (o.track) box(x, y, o.track, h, h * .25, COLOR.text + '18'); if (k > 0) box(x, y, Math.max(h * .2, w * clamp(k)), h, h * .25, color) }
// items = [{label, value, color}]. Horizontal bars, scaled to the largest value; show = how the number is written
function barChart(items, x, y, w, h, t, o = {}) { const max = o.max || Math.max(...items.map(i => i.value)), row = h / items.length, show = o.show || (v => thousands(v)); items.forEach((it, n) => { const a = t - n * .18; if (a <= 0) return; const k = easeOut(a / .9), Y = y + n * row, s = Math.min(34, row / U * .28);
  withAlpha(prog(a, 0, .2), () => { text(it.label, x, Y + row * .22, s, { align: 'left', weight: 600, max: w * .7 }); text(show(Math.round(it.value * k * 100) / 100 === it.value ? it.value : Math.round(it.value * k)), x + w, Y + row * .22, s, { align: 'right', color: it.color || COLOR.accent }); bar(x, Y + row * .45, w * it.value / max, row * .32, k, it.color || COLOR.primary, { track: w }) }) }) }
// values = [n, n, ...], drawn from left to right
function lineChart(values, x, y, w, h, t, o = {}) { const lo = o.min ?? Math.min(...values), hi = o.max ?? Math.max(...values), k = easeInOut(t / (o.dur || 1.6)) * (values.length - 1), P = i => [x + w * i / (values.length - 1), y + h - h * (values[i] - lo) / (hi - lo || 1)], c = o.color || COLOR.accent;
  withAlpha(.25, () => { g.strokeStyle = COLOR.text; g.lineWidth = 3 * U; g.beginPath(); g.moveTo(x, y); g.lineTo(x, y + h); g.lineTo(x + w, y + h); g.stroke() }); g.save(); g.strokeStyle = c; g.lineWidth = 9 * U; g.lineCap = g.lineJoin = 'round'; g.beginPath(); g.moveTo(...P(0)); let e = P(0);
  for (let i = 1; i < values.length; i++) { const f = clamp(k - i + 1); if (f <= 0) break; const a = P(i - 1), b = P(i); e = [mix(a[0], b[0], f), mix(a[1], b[1], f)]; g.lineTo(...e) } g.stroke(); g.restore(); circle(e[0], e[1], 14 * U, c, COLOR.background, 5 * U);
  (o.labels || []).forEach((l, i, a) => text(l, x + w * i / Math.max(1, a.length - 1), y + h + 40 * U, 26, { weight: 600, color: COLOR.muted })) }
// pts = [{at: 0 to 1, title, note, t: second it enters}]; reach = 0 to 1, how far the line is filled. Vertical in vertical videos
function timeline(pts, t, o = {}) { const v = o.vertical ?? VERTICAL, a = v ? H * .2 : W * .12, b = v ? H * .8 : W * .88, c = v ? W * .25 : H * .52, P = f => v ? [c, mix(a, b, f)] : [mix(a, b, f), c], k = easeOut(t / .9); g.save(); g.lineCap = 'round'; g.lineWidth = 11 * U; g.strokeStyle = COLOR.text + '30'; g.beginPath(); g.moveTo(...P(0)); g.lineTo(...P(1)); g.stroke();
  g.strokeStyle = COLOR.primary; g.beginPath(); g.moveTo(...P(0)); g.lineTo(...P((o.reach ?? 1) * k)); g.stroke(); g.restore(); const room = v ? W * .6 : W * .8 / pts.length;
  pts.forEach(q => { const [x, y] = P(q.at), s = t - (q.t || 0); at(x, y, spring(s / .4), () => { circle(0, 0, 19 * U, COLOR.background, q.color || COLOR.accent, 7 * U); if (v) { text(q.title, 52 * U, q.note ? -16 * U : 0, 48, { align: 'left', max: room, color: q.color }); if (q.note) text(q.note, 52 * U, 34 * U, 28, { align: 'left', weight: 500, max: room, color: COLOR.muted }) } else { text(q.title, 0, -72 * U, 52, { max: room, color: q.color }); if (q.note) text(q.note, 0, 66 * U, 28, { weight: 500, max: room, color: COLOR.muted }) } }) }) }
// numbered or checked list. items = [text], times = second each one enters
function list(items, x, y, width, t, o = {}) { const size = o.size || 46, row = size * U * (o.leading || 1.9); items.forEach((s, i) => { const a = t - (o.times ? o.times[i] : i * .5); if (a <= 0) return; const k = easeOut(a / .4), Y = y + i * row; withAlpha(k * (o.current != null && o.current !== i ? .4 : 1), () => { const X = x + (1 - k) * -40 * U, r = size * U * .55;
  if (o.check) check(X + r, Y, r * .6, a - .1); else { circle(X + r, Y, r, COLOR.primary); text(String(i + 1), X + r, Y + 2 * U, size * .62, { color: isLight(COLOR.primary) ? COLOR.black : COLOR.white }) } text(s, X + r * 2 + 24 * U, Y, size, { align: 'left', weight: 600, max: width - r * 2 - 24 * U }) }) }) }
// card centered on x, y; draw() works with the origin at the center
function card(x, y, w, h, t, color, draw, dim = 0) { const k = spring(t / .45); withAlpha(prog(t, 0, .12) * (1 - dim * .6), () => at(x, y + (1 - k) * 60 * U, k, () => { g.save(); g.shadowColor = '#0006'; g.shadowBlur = 34 * U; box(-w / 2, -h / 2, w, h, 30 * U, COLOR.panel); g.restore(); box(-w / 2, -h / 2, w, h, 30 * U, null, color || COLOR.primary, 5 * U); draw && draw() })) }
// two sides: {title, points: [..], color}. Stacks in vertical videos; winner = 0 or 1 highlights a side
function versus(a, b, t, o = {}) { const w = VERTICAL ? W * .86 : W * .41, h = VERTICAL ? H * .33 : H * .62, m = [a, b]; m.forEach((s, i) => { const x = VERTICAL ? W / 2 : W * (.27 + .46 * i), y = VERTICAL ? H * (.29 + .4 * i) : H * .53, c = s.color || [COLOR.primary, COLOR.secondary][i]; card(x, y, w, h, t - i * .25, c, () => { text(s.title, 0, -h * .36, 54, { max: w * .86, color: COLOR.accent }); (s.points || []).forEach((p, n) => caption(p, 0, -h * .14 + n * h * .17, t - .5 - i * .25 - n * .25, 36, { max: w * .86, spacing: 0 })) }, o.winner != null && o.winner !== i ? prog(t, o.winnerAt || 0, .4) : 0) });
  withAlpha(prog(t, .5, .2), () => at(W / 2, VERTICAL ? H * .49 : H * .53, spring((t - .5) / .4), () => { circle(0, 0, 52 * U, COLOR.accent); text('VS', 0, 2 * U, 42, { color: isLight(COLOR.accent) ? COLOR.black : COLOR.white }) })) }
function quote(s, author, t, o = {}) { const w = W * (VERTICAL ? .82 : .7), size = o.size || (VERTICAL ? 58 : 62); withAlpha(easeOut(t / .4) * .5, () => text('“', W / 2, H * .24, 260, { color: COLOR.accent })); const h = paragraph(s, W / 2, H * .5, w, size, t); if (author) caption(author, W / 2, H * .5 + h / 2 + 70 * U, t - .6, 34, { color: COLOR.accent }) }
// code or terminal, typed out. mark = line to highlight (from 0)
function code(src, x, y, w, t, o = {}) { const ls = src.split('\n'), size = (o.size || 32) * U, h = size * 1.6, total = src.length, shown = o.typed === false ? total : Math.floor(t * (o.speed || 40)); at(x, y, 1, () => { box(-w / 2, -h * (ls.length / 2 + 1), w, h * (ls.length + 1.6), 18 * U, '#12141b', '#ffffff22', 3 * U); let n = 0; ls.forEach((l, i) => { const Y = (i - (ls.length - 1) / 2) * h + h * .2; if (o.mark === i) box(-w / 2 + 8 * U, Y - h / 2, w - 16 * U, h, 8 * U, COLOR.accent + '30'); const s = l.slice(0, clamp(shown - n, 0, l.length)); n += l.length + 1; setFont(size, 500, 0, 'Consolas, Menlo, "DejaVu Sans Mono", monospace'); g.textAlign = 'left'; g.fillStyle = '#7d879c'; g.fillText(String(i + 1), -w / 2 + 24 * U, Y); g.fillStyle = '#e8ecf5'; g.fillText(s, -w / 2 + 88 * U, Y) }) }) }
// name and role in the lower corner, for interviews
function lowerThird(name, role, t, d = 5) { const k = easeOut(t / .5) * (1 - easeInOut((t - d + .5) / .5)); if (k <= 0) return; const y = H * (VERTICAL ? .68 : .82), x = 70 * U; withAlpha(k, () => at(x - (1 - k) * 80 * U, y, 1, () => { setFont(46 * U, 700); const w = Math.max(g.measureText(name).width, 260 * U) + 90 * U; box(0, -48 * U, Math.min(w, W * .8), 116 * U, 14 * U, COLOR.panel + 'e8'); box(0, -48 * U, 10 * U, 116 * U, 4 * U, COLOR.accent); text(name, 36 * U, -10 * U, 46, { align: 'left', max: W * .7 }); text(role || '', 36 * U, 38 * U, 28, { align: 'left', weight: 500, color: COLOR.muted, max: W * .7 }) })) }

// ---------- objects
function arrow(x0, y0, x1, y1, k, color = COLOR.accent, l = 10 * U) { if (k <= 0) return; const a = Math.atan2(y1 - y0, x1 - x0), X = mix(x0, x1, k), Y = mix(y0, y1, k); g.save(); g.strokeStyle = color; g.lineWidth = l; g.lineCap = 'round'; g.beginPath(); g.moveTo(x0, y0); g.lineTo(X, Y); g.stroke(); g.translate(X, Y); g.rotate(a); poly([[l * 2.6, 0], [-l * 1.2, -l * 2], [-l * 1.2, l * 2]], color); g.restore() }
function cross(x, y, s, t, color = COLOR.bad) { const a = easeOut(t / .18), b = easeOut((t - .12) / .18); if (a <= 0) return; g.save(); g.lineCap = 'round'; g.lineWidth = s * .24; g.strokeStyle = color; g.beginPath(); g.moveTo(x - s, y - s); g.lineTo(x - s + 2 * s * a, y - s + 2 * s * a); if (b > 0) { g.moveTo(x + s, y - s); g.lineTo(x + s - 2 * s * b, y - s + 2 * s * b) } g.stroke(); g.restore() }
function check(x, y, s, t, color = COLOR.good) { const a = clamp(t / .3); if (a <= 0) return; const u = clamp(a / .4), v = clamp((a - .4) / .6); g.save(); g.lineCap = g.lineJoin = 'round'; g.lineWidth = s * .3; g.strokeStyle = color; g.beginPath(); g.moveTo(x - s, y); g.lineTo(x - s + s * .7 * u, y + s * .7 * u); if (v > 0) g.lineTo(x - s * .3 + s * 1.4 * v, y + s * .7 - s * 1.6 * v); g.stroke(); g.restore() }
function waves(x, y, r0, r1, t, color = COLOR.accent, n = 4) { for (let i = 0; i < n; i++) { const f = (t * .5 + i / n) % 1; withAlpha((1 - f) * .8 * prog(f, 0, .12), () => circle(x, y, mix(r0, r1, f), null, color, 6 * U)) } }
function clock(x, y, R, hours, t) { at(x, y, spring(t / .45), () => { circle(0, 0, R, COLOR.panel, COLOR.primary, R * .05); for (let i = 0; i < 12; i++) { g.save(); g.rotate(i / 12 * TAU); g.fillStyle = COLOR.text; g.fillRect(-R * .012, -R * .9, R * .024, R * .12); g.restore() } for (const [a, l, w, c] of [[hours / 12 * TAU, .5, .055, COLOR.text], [hours * TAU, .78, .03, COLOR.accent]]) { g.save(); g.rotate(a); g.strokeStyle = c; g.lineWidth = R * w; g.lineCap = 'round'; g.beginPath(); g.moveTo(0, R * .1); g.lineTo(0, -R * l); g.stroke(); g.restore() } circle(0, 0, R * .05, COLOR.accent) }) }
function calendar(x, y, s, label, t) { at(x, y, s * U * spring(t / .45), () => { g.save(); g.shadowColor = '#0008'; g.shadowBlur = 40; box(-230, -210, 460, 430, 30, '#f6f6fb'); g.restore(); box(-230, -210, 460, 110, [30, 30, 0, 0], COLOR.accent); for (const X of [-130, 130]) box(X - 12, -245, 24, 70, 12, '#3a3f4d'); setFont(150, 800); const w = g.measureText(label).width; if (w > 400) setFont(150 * 400 / w, 800); g.textAlign = 'center'; g.fillStyle = '#23263a'; g.fillText(label, 0, 66) }) }
function gauge(x, y, r, k, t, o = {}) { const v = k * easeOut(t / 1.1); g.save(); g.lineCap = 'round'; g.lineWidth = r * .18; g.strokeStyle = COLOR.text + '22'; g.beginPath(); g.arc(x, y, r, PI * .8, PI * 2.2); g.stroke(); g.strokeStyle = o.color || COLOR.accent; if (v > 0) { g.beginPath(); g.arc(x, y, r, PI * .8, PI * (.8 + 1.4 * clamp(v))); g.stroke() } g.restore(); text(o.label || Math.round(v * 100) + '%', x, y, r / U * .5) }
function bulb(x, y, s, on) { if (on > 0) glow(x, y, s * 3.2, '#ffc94a', .6 * on); circle(x, y, s, on > .5 ? '#ffe48a' : blend(COLOR.panel, COLOR.text, .25)); box(x - s * .42, y + s * .85, s * .84, s * .62, s * .1, blend(COLOR.panel, COLOR.text, .5)) }
// simple character. look: 1 right, -1 left; arm in radians; o.skin, o.shirt, o.hair
function person(x, y, s, t, o = {}) { at(x, y, s * U, () => { const b = Math.sin(t * 2.2 + (o.phase || 0)) * 3, skin = o.skin || '#c98d66'; box(-34, 70, 28, 110, 10, '#2b2f45'); box(6, 70, 28, 110, 10, '#2b2f45'); box(-48, -50 + b, 96, 140, 36, o.shirt || COLOR.primary); g.save(); g.translate(38, -22 + b); g.rotate(o.arm ?? (-.25 + Math.sin(t * 2) * .08)); box(-12, -8, 26, 96, 13, blend(o.shirt || COLOR.primary, '#000000', .18)); circle(1, 92, 14, skin); g.restore();
  circle(0, -98 + b, 46, skin); g.fillStyle = o.hair || '#2a2233'; g.beginPath(); g.arc(0, -104 + b, 48, PI * .98, TAU); g.fill(); const d = o.look ?? 1; for (const e of [12, 34]) circle(e * d, -92 + b, 6, '#15102e'); if (o.smile !== false) { g.strokeStyle = '#15102e'; g.lineWidth = 4; g.beginPath(); g.arc(23 * d, -80 + b, 11, .2, PI - .2); g.stroke() } }) }
// dashed route between points: pts = [[x, y, 'Name'], ...], k from 0 to 1
function route(pts, k, color = COLOR.accent) { const L = pts.slice(1).map((q, i) => Math.hypot(q[0] - pts[i][0], q[1] - pts[i][1])), T = L.reduce((a, b) => a + b, 0); let r = T * clamp(k), sum = 0; g.save(); g.strokeStyle = color; g.lineWidth = 10 * U; g.lineCap = 'round'; g.setLineDash([24 * U, 22 * U]); g.beginPath(); g.moveTo(pts[0][0], pts[0][1]);
  L.forEach((l, i) => { if (r <= 0) return; const f = Math.min(1, r / l); g.lineTo(mix(pts[i][0], pts[i + 1][0], f), mix(pts[i][1], pts[i + 1][1], f)); r -= l }); g.stroke(); g.restore(); pts.forEach((q, i) => { if (i) sum += L[i - 1]; const v = i ? clamp((T * k - sum) / 60 + .01) : 1; if (T * k >= sum) at(q[0], q[1], spring(v), () => { circle(0, 0, 16 * U, color, COLOR.text, 5 * U); if (q[2]) text(q[2], 0, -46 * U, 34) }) }) }

// ---------- scenes, shots and transitions
const TRANSITIONS = ['left', 'right', 'up', 'zoom', 'fade', 'cut'], SCENES = {};
function S(id, ...shots) { SCENES[id] = shots }
let SHOTS = [], TIMES;
const plain = s => s.toLowerCase().normalize('NFD').replace(/\p{M}/gu, '').replace(/[^\p{L}\p{N} ]/gu, '').replace(/ +/g, ' ').trim();
function when(c, f) { if (typeof f === 'number') return c.start + f; const a = plain(f).split(' '), w = c.words; for (let i = 0; i <= w.length - a.length; i++) if (a.every((x, j) => plain(w[i + j][0]) === x)) return w[i][1]; throw new Error(c.id + ': phrase not found in the narration: ' + f) }
function prepare(tp) { TIMES = tp; const bad = [];
  tp.scenes.forEach((c, ci) => { const shots = SCENES[c.id]; if (!shots) { bad.push('scenes.js has no ' + c.id); return } const starts = shots.map((q, i) => i ? when(c, q[0]) : c.start);
    shots.forEach((q, i) => { const a = starts[i], b = i + 1 < shots.length ? starts[i + 1] : c.end; if (b - a < .7) bad.push(c.id + ', shot ' + i + ': shorter than 0.7 s'); if (q[2] && !TRANSITIONS.includes(q[2])) bad.push(c.id + ', shot ' + i + ': unknown transition "' + q[2] + '"; use ' + TRANSITIONS.join(', '));
      SHOTS.push({ a, b, f: q[1], tr: q[2] || (i === 0 && ci && c.beat !== tp.scenes[ci - 1].beat ? 'zoom' : i ? 'cut' : 'fade'), q: f => when(c, f) - a }) }) }); if (bad.length) throw new Error(bad.join(' | ')) }
const A = newCanvas(), B = newCanvas(), TR = .4, BEFORE = .15;
function drawShot(k, T, target) { const s = SHOTS[k], old = g; g = target.getContext('2d'); g.save(); g.globalAlpha = 1; g.clearRect(0, 0, W, H); s.f(T - s.a, s.b - s.a, s.q); vignette(); g.restore(); g = old }
function frame(n) { const T = n / FPS; let k = SHOTS.findIndex((s, i) => T < s.b - (i + 1 < SHOTS.length && SHOTS[i + 1].tr !== 'cut' ? BEFORE : 0)); if (k < 0) k = SHOTS.length - 1; const s = SHOTS[k], x = (T - (s.a - BEFORE)) / TR; g = screenCanvas.getContext('2d'); g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1;
  if (k === 0 || x >= 1 || s.tr === 'cut') { drawShot(k, T, A); g.drawImage(A, 0, 0) }
  else { drawShot(k - 1, T, A); drawShot(k, T, B); const N = 9, tr = s.tr; g.fillStyle = '#000'; g.fillRect(0, 0, W, H);          // N passes = motion blur
    for (let i = 0; i < N; i++) { const e = easeInOut(clamp(x + (i / N - .5) * .16)); g.globalAlpha = 1 / (i + 1);
      if (tr === 'zoom') { const f = clamp((e - .25) / .5), z = (c, s, a) => { g.globalAlpha = a / (i + 1); g.drawImage(c, W / 2 * (1 - s), H / 2 * (1 - s), W * s, H * s) }; if (f < 1) z(A, 1 + e * 1.1, 1); if (f > 0) z(B, 1 + (1 - e) * .2, f) }
      else if (tr === 'fade') { g.drawImage(A, 0, 0); g.globalAlpha = e / (i + 1); g.drawImage(B, 0, 0) }
      else { const dx = tr === 'left' ? -1 : tr === 'right' ? 1 : 0, dy = tr === 'up' ? -1 : 0; g.drawImage(A, dx * e * W, dy * e * H); g.drawImage(B, dx * (e - 1) * W, dy * (e - 1) * H) } } g.globalAlpha = 1 }
  const f = TIMES.end - T; if (f < .4) { g.globalAlpha = clamp(1 - f / .4); g.fillStyle = '#000'; g.fillRect(0, 0, W, H); g.globalAlpha = 1 } }
async function render(n) { for (let i = 0; i < 8; i++) { pending = []; frame(n); if (!pending.length) return; await Promise.all(pending) } throw new Error('frame ' + n + ': a picture did not load') }
async function start() { const w = new URLSearchParams(location.search).get('w'); try { if (window.LOAD_ERROR) throw new Error(window.LOAD_ERROR); await document.fonts.ready; prepare(await (await fetch('/times.json')).json());
  for (const n of await (await fetch('/work?w=' + w)).json()) { await render(n); freeCache(); const b = await new Promise(r => screenCanvas.toBlob(r, 'image/jpeg', .94)); if (!(await fetch('/frame?w=' + w + '&n=' + n, { method: 'POST', body: b })).ok) throw new Error('the server refused a frame') }
  await fetch('/end?w=' + w, { method: 'POST', body: '' }) } catch (e) { await fetch('/error?w=' + w, { method: 'POST', body: String(e && e.stack || e) }) } }

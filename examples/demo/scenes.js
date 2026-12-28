// Demonstration of the engine, without voice: shots start at numbers (seconds).
// The same code works in 16:9, 9:16, 1:1 and 4:5, because everything uses W, H and U.
S('c001', [0, (t, d) => { background('base', t); gridLines(t); particles(t, 50);
  big(countTo(0, 13, t, 1), W / 2, H * .46, 330, t); caption('kinds of video', W / 2, H * .46 + 210 * U, t - .8, 58) }],
  [2.3, (t, d) => { background('accent', t); particles(t, 50); paragraph('One team for all of them?', W / 2, H * .5, W * .8, 104, t, { weight: 800 }) }, 'zoom']);

S('c002', [0, (t, d) => { background('calm', t); caption('Charts that count', W / 2, H * .16, t, 58, { color: COLOR.accent });
  barChart([{ label: 'First', value: 42 }, { label: 'Second', value: 67 }, { label: 'Third', value: 91, color: COLOR.accent }], W * .12, H * .27, W * .76, H * (VERTICAL ? .4 : .58), t - .3, { max: 100 }) }]);

S('c003', [0, (t, d) => { background('base', t); caption('Time that moves', W / 2, H * .14, t, 58, { color: COLOR.accent });
  timeline([{ at: 0, title: 'Idea', note: 'brief', t: .4 }, { at: .33, title: 'Script', note: 'checked', t: 1.1 }, { at: .66, title: 'Voice', note: 'timed', t: 1.8 }, { at: 1, title: 'Video', note: 'reviewed', t: 2.5, color: COLOR.accent }], t, { reach: easeInOut(t / 3) }) }, 'left']);

S('c004', [0, (t, d) => { background('calm', t); caption('Choices side by side', W / 2, H * .08, t, 54, { color: COLOR.accent });
  versus({ title: 'Template', points: ['same every time', 'fast', 'forgettable'] }, { title: 'Format card', points: ['beats and versions', 'its own checks', 'easy to extend'] }, t, { winner: 1, winnerAt: 2.6 }) }, 'up']);

S('c005', [0, (t, d) => { background('base', t); caption('Data that tells a story', W / 2, H * .13, t, 58, { color: COLOR.accent });
  lineChart([12, 18, 15, 26, 31, 48, 74], W * .14, H * .26, W * .72, H * (VERTICAL ? .36 : .5), t - .3, { min: 0, labels: ['Mon', 'Wed', 'Fri', 'Sun'], dur: 2.4 }) }, 'left']);

S('c006', [0, (t, d) => { background('accent', t); particles(t, 80);
  ['script', 'voice', 'picture', 'sound', 'review'].forEach((s, i) => { const a = i / 5 * TAU - PI / 2 - t * .04, k = easeOut((t - i * .15) / .8); tag(s, W / 2 + Math.cos(a) * W * mix(.6, .34, k), H * .5 + Math.sin(a) * H * mix(.6, .32, k), t - i * .15, i % 2 ? COLOR.accent : COLOR.text, 42) });
  big('Any video', W / 2, H * .5, 150, t - .9, COLOR.text) }, 'zoom']);

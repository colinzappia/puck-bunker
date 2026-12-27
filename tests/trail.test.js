const test = require('node:test');
const assert = require('node:assert/strict');
const html = require('node:fs').readFileSync(require.resolve('../studio-editor.html'), 'utf8');
const trail = Function(html.match(/const GAP = [^;]+;/)[0] + '\n' +
  html.match(/function trailPoints[^]*?\n}/)[0] + '\nreturn trailPoints;')();
const pts = [0, .2, .4, .6, 1.08, 1.28].map(t => ({ t }));

test('seeking only shows recent history', () => {
  assert.deepEqual(trail(pts, .55, .4), pts.slice(1,3));
  assert.deepEqual(trail(pts, -.1, 3), []);
  assert.deepEqual(trail([], 1, 3), []);
});
test('no line to a new segment or stale position', () => {
  assert.deepEqual(trail(pts, .85, 3), []);
  assert.deepEqual(trail(pts, 1.3, 3), pts.slice(4));
  assert.deepEqual(trail(pts, 2, 3), []);
});

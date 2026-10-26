import test from 'node:test';
import assert from 'node:assert/strict';
import { themedMapStyle, applyMapTheme } from '../traffic-app/src/utils/mapTheme.js';

test('map palettes cover overview and preview layers without changing the original style', () => {
  const style = { version: 8, layers: [
    { id: 'earth', type: 'fill', paint: { 'fill-color': '#000000' } },
    { id: 'road_highway', type: 'line', paint: { 'line-color': '#000000', 'line-width': 2 } },
    { id: 'road_label_named', type: 'symbol', paint: { 'text-color': '#000000' } },
  ] };
  const light = themedMapStyle(style, false);
  const dark = themedMapStyle(style, true);
  for (let i = 0; i < style.layers.length; i++) {
    assert.notDeepEqual(light.layers[i].paint, dark.layers[i].paint);
  }
  assert.equal(style.layers[0].paint['fill-color'], '#000000');
  assert.equal(light.layers[1].paint['line-width'], 2);
});

test('theme changes update existing map paint without replacing its style', () => {
  const calls = [];
  const map = {
    getStyle: () => ({}),
    getLayer: id => ['earth', 'road_highway'].includes(id),
    setPaintProperty: (...args) => calls.push(args),
  };
  applyMapTheme(map, false);
  const light = calls.splice(0);
  applyMapTheme(map, true);
  assert.deepEqual(light.map(call => call.slice(0, 2)), calls.map(call => call.slice(0, 2)));
  assert.notDeepEqual(light, calls);
  assert.equal(calls.length, 2);
});

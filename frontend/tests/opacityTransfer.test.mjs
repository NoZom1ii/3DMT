import assert from 'node:assert/strict'
import test from 'node:test'

import {
  BACKGROUND_OPACITY,
  DEFAULT_RESISTIVE_OPACITY,
  buildConductiveShellOpacities,
  isSelectedByThresholds,
  opacityForResistivity,
} from '../src/gis/opacityTransfer.ts'

test('default display prioritizes the conductive end over the resistive end', () => {
  assert.equal(opacityForResistivity(1, 1, 10_000, null, null), 1)
  assert.equal(opacityForResistivity(100, 1, 10_000, null, null), BACKGROUND_OPACITY)
  assert.equal(
    opacityForResistivity(10_000, 1, 10_000, null, null),
    DEFAULT_RESISTIVE_OPACITY,
  )
})

test('two thresholds make unmatched opacity zero', () => {
  assert.equal(opacityForResistivity(30, 1, 10_000, 30, 1_000), 1)
  assert.equal(opacityForResistivity(300, 1, 10_000, 30, 1_000), 0)
  assert.equal(opacityForResistivity(1_000, 1, 10_000, 30, 1_000), 1)
})

test('explicit thresholds select only either matching end while blank keeps all cells', () => {
  assert.equal(isSelectedByThresholds(300, null, null), true)
  assert.equal(isSelectedByThresholds(30, 30, 1_000), true)
  assert.equal(isSelectedByThresholds(300, 30, 1_000), false)
  assert.equal(isSelectedByThresholds(1_000, 30, 1_000), true)
  assert.equal(isSelectedByThresholds(30, 30, null), true)
  assert.equal(isSelectedByThresholds(1_000, 30, null), false)
})

test('one threshold only brightens the selected side', () => {
  assert.equal(opacityForResistivity(10, 1, 10_000, 30, null), 1)
  assert.equal(opacityForResistivity(10_000, 1, 10_000, 30, null), 0)
  assert.equal(opacityForResistivity(1, 1, 10_000, null, 1_000), 0)
  assert.equal(opacityForResistivity(1_000, 1, 10_000, null, 1_000), 1)
})

test('conductive shell fades only selected conductor cells from 70 to 100 percent', () => {
  const shape = [5, 5]
  const layer = new Array(25).fill(10)
  const factors = buildConductiveShellOpacities({
    valuesByLayer: [layer, layer, layer, layer, layer],
    horizontalCellShape: shape,
    hiddenShallowLayerCount: 0,
    colorMinimumOhmM: 1,
    colorMaximumOhmM: 10_000,
    conductiveThresholdOhmM: 30,
    resistiveThresholdOhmM: 1_000,
  })

  assert.ok(Math.abs(factors[0][0] - 0.7) < 1e-6)
  assert.ok(Math.abs(factors[1][1 * 5 + 1] - 0.85) < 1e-6)
  assert.equal(factors[2][2 * 5 + 2], 1)
})

test('non-conductive cells do not receive shell fading', () => {
  const factors = buildConductiveShellOpacities({
    valuesByLayer: [[100, 100, 100, 100]],
    horizontalCellShape: [2, 2],
    hiddenShallowLayerCount: 0,
    colorMinimumOhmM: 1,
    colorMaximumOhmM: 10_000,
    conductiveThresholdOhmM: 30,
    resistiveThresholdOhmM: null,
  })
  assert.deepEqual([...factors[0]], [1, 1, 1, 1])
  assert.equal(opacityForResistivity(100, 1, 10_000, 30, null, factors[0][0]), 0)
})

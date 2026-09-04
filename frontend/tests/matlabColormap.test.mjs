import assert from 'node:assert/strict'
import test from 'node:test'

import {
  MATLAB_REVERSED_JET_64,
  matlabReversedJetColor,
  matlabReversedJetColorIndex,
} from '../src/gis/matlabColormap.ts'

test('builds the exact 64-entry reversed MATLAB jet table', () => {
  assert.equal(MATLAB_REVERSED_JET_64.length, 64)
  assert.deepEqual(MATLAB_REVERSED_JET_64[0], [0.5, 0, 0])
  assert.deepEqual(MATLAB_REVERSED_JET_64[63], [0, 0, 0.5625])
})

test('uses the MATLAB log10 range and round-to-nearest color index', () => {
  assert.deepEqual(
    [1, 10, 100, 1_000, 10_000].map((value) =>
      matlabReversedJetColorIndex(value, 1, 10_000),
    ),
    [0, 16, 32, 47, 63],
  )
})

test('clamps values outside caxis to the MATLAB endpoint colors', () => {
  assert.deepEqual(
    matlabReversedJetColor(0.1, 1, 10_000),
    MATLAB_REVERSED_JET_64[0],
  )
  assert.deepEqual(
    matlabReversedJetColor(100_000, 1, 10_000),
    MATLAB_REVERSED_JET_64[63],
  )
})

import assert from 'node:assert/strict'
import test from 'node:test'

import {
  clipFaultPartToBoundingBox,
  faultPartMidpoint,
  longestFaultPart,
} from '../src/gis/faultGeometry.ts'

const bbox = [0, 0, 10, 10]

test('keeps a line completely inside the display box', () => {
  assert.deepEqual(clipFaultPartToBoundingBox([[2, 3], [8, 7]], bbox), [
    [[2, 3], [8, 7]],
  ])
})

test('clips a segment whose endpoints are both outside the display box', () => {
  assert.deepEqual(clipFaultPartToBoundingBox([[-5, 5], [15, 5]], bbox), [
    [[0, 5], [10, 5]],
  ])
})

test('splits a polyline that leaves and later re-enters the display box', () => {
  assert.deepEqual(
    clipFaultPartToBoundingBox(
      [[2, 2], [5, 5], [12, 12], [12, 2], [5, 2]],
      bbox,
    ),
    [
      [[2, 2], [5, 5], [10, 10]],
      [[10, 2], [5, 2]],
    ],
  )
})

test('removes a line completely outside the display box', () => {
  assert.deepEqual(clipFaultPartToBoundingBox([[-5, -5], [-1, -1]], bbox), [])
})

test('removes a fragment located only in the former outer extension', () => {
  const coreBbox = [2, 2, 8, 8]
  assert.deepEqual(
    clipFaultPartToBoundingBox([[0.5, 5], [1.5, 5]], coreBbox),
    [],
  )
})

test('places the label midpoint on the clipped visible line', () => {
  assert.deepEqual(faultPartMidpoint([[0, 5], [4, 5], [10, 5]]), [5, 5])
})

test('chooses the geometrically longest visible part for the label', () => {
  const denselySampledShortPart = [[0, 0], [1, 0], [2, 0], [3, 0]]
  const sparseLongPart = [[0, 0], [10, 0]]
  assert.equal(
    longestFaultPart([denselySampledShortPart, sparseLongPart]),
    sparseLongPart,
  )
})

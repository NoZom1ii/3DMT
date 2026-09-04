import assert from 'node:assert/strict'
import test from 'node:test'
import {
  DEFAULT_BASEMAP_SETTINGS,
  loadBasemapSettings,
  validateBasemapSettings,
} from '../src/gis/basemaps.ts'

test('offline grid needs no credentials', () => {
  assert.equal(validateBasemapSettings(DEFAULT_BASEMAP_SETTINGS), '')
})

test('online providers require credentials and Mapbox rejects secret tokens', () => {
  assert.match(validateBasemapSettings({ ...DEFAULT_BASEMAP_SETTINGS, id: 'tianditu-imagery' }), /Key/)
  assert.match(validateBasemapSettings({ ...DEFAULT_BASEMAP_SETTINGS, id: 'mapbox-streets', mapboxToken: 'sk.test' }), /公开/)
  assert.equal(validateBasemapSettings({ ...DEFAULT_BASEMAP_SETTINGS, id: 'mapbox-streets', mapboxToken: 'pk.test' }), '')
})

test('custom tiles require all XYZ placeholders', () => {
  assert.match(validateBasemapSettings({ ...DEFAULT_BASEMAP_SETTINGS, id: 'custom-xyz', customUrl: 'https://example.com/{z}/{x}.png' }), /同时包含/)
})

test('custom tiles reject file URLs and embedded passwords', () => {
  for (const customUrl of ['file:///tiles/{z}/{x}/{y}.png', 'https://user:secret@example.com/{z}/{x}/{y}.png']) {
    assert.match(validateBasemapSettings({ ...DEFAULT_BASEMAP_SETTINGS, id: 'custom-xyz', customUrl }), /HTTP/)
  }
  assert.equal(validateBasemapSettings({ ...DEFAULT_BASEMAP_SETTINGS, id: 'custom-xyz', customUrl: 'http://127.0.0.1:8080/{z}/{x}/{y}.png' }), '')
})

test('malformed local settings fall back without throwing', () => {
  const previous = Object.getOwnPropertyDescriptor(globalThis, 'localStorage')
  try {
    for (const stored of ['null', '{', '{"id":"invalid","tiandituKey":42,"mapboxToken":null}']) {
      Object.defineProperty(globalThis, 'localStorage', { configurable: true, value: { getItem: () => stored } })
      assert.deepEqual(loadBasemapSettings(), DEFAULT_BASEMAP_SETTINGS)
    }
  } finally {
    if (previous) Object.defineProperty(globalThis, 'localStorage', previous)
    else delete globalThis.localStorage
  }
})

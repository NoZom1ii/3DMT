import {
  Cartesian3,
  Color,
  EllipsoidTerrainProvider,
  ImageryLayer,
  Math as CesiumMath,
  Viewer,
} from 'cesium'

import { createFallbackGridProvider } from './basemaps'

export const STUDY_AREA_VIEW = {
  longitude: 87.5,
  latitude: 31.5,
  height: 10_000_000,
} as const

export async function createMtViewer(container: HTMLElement): Promise<Viewer> {
  const gridImagery = createFallbackGridProvider()

  const viewer = new Viewer(container, {
    animation: false,
    baseLayer: new ImageryLayer(gridImagery),
    baseLayerPicker: false,
    fullscreenButton: false,
    geocoder: false,
    homeButton: false,
    infoBox: false,
    navigationHelpButton: false,
    sceneModePicker: false,
    selectionIndicator: false,
    terrainProvider: new EllipsoidTerrainProvider(),
    timeline: false,
    requestRenderMode: true,
    maximumRenderTimeChange: Number.POSITIVE_INFINITY,
    skyBox: false,
  })

  viewer.scene.backgroundColor = Color.fromCssColorString('#d7dfe7')
  viewer.scene.globe.baseColor = Color.fromCssColorString('#d9e1e8')
  viewer.scene.globe.enableLighting = false
  viewer.scene.globe.showGroundAtmosphere = false
  viewer.scene.highDynamicRange = false

  flyToStudyArea(viewer, 0)
  return viewer
}

export function flyToStudyArea(viewer: Viewer, duration = 0.8): void {
  const view = {
    destination: Cartesian3.fromDegrees(
      STUDY_AREA_VIEW.longitude,
      STUDY_AREA_VIEW.latitude,
      STUDY_AREA_VIEW.height,
    ),
    orientation: {
      heading: 0,
      pitch: CesiumMath.toRadians(-90),
      roll: 0,
    },
  }

  if (duration <= 0) {
    viewer.camera.setView(view)
    return
  }

  viewer.camera.flyTo({ ...view, duration })
}

export function setGlobeOpacity(viewer: Viewer, opacity: number): void {
  const alpha = Math.min(1, Math.max(0.05, opacity))
  const translucency = viewer.scene.globe.translucency

  translucency.enabled = alpha < 0.999
  translucency.frontFaceAlpha = alpha
  translucency.backFaceAlpha = alpha
  viewer.scene.requestRender()
}

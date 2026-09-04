import {
  Cartesian2,
  Cartesian3,
  Color,
  ConstantProperty,
  CustomDataSource,
  DistanceDisplayCondition,
  Entity,
  LabelStyle,
  NearFarScalar,
  Rectangle,
  ScreenSpaceEventHandler,
  ScreenSpaceEventType,
  Viewer,
} from 'cesium'

import type {
  StationFeature,
  StationLayerResponse,
  SurfaceGridLayerResponse,
} from '../api/models'

const STATION_HEIGHT_M = 50
const GRID_HEIGHT_M = 30
const LABEL_MAXIMUM_DISTANCE_M = 300_000

export class ModelLayerController {
  private readonly viewer: Viewer
  private readonly onStationSelected: (station: StationFeature | null) => void
  private readonly stationSource = new CustomDataSource('model-stations')
  private readonly gridSource = new CustomDataSource('model-surface-grid')
  private readonly stationByEntityId = new Map<string, StationFeature>()
  private readonly clickHandler: ScreenSpaceEventHandler
  private coreBbox: [number, number, number, number] | null = null
  private stationLabelsVisible = true

  constructor(
    viewer: Viewer,
    onStationSelected: (station: StationFeature | null) => void,
  ) {
    this.viewer = viewer
    this.onStationSelected = onStationSelected
    void viewer.dataSources.add(this.gridSource)
    void viewer.dataSources.add(this.stationSource)
    this.clickHandler = new ScreenSpaceEventHandler(viewer.scene.canvas)
    this.clickHandler.setInputAction((movement: { position: Cartesian2 }) => {
      const picked = viewer.scene.pick(movement.position)
      const entity = picked && 'id' in picked ? picked.id : undefined
      const entityId = entity instanceof Entity ? entity.id : ''
      this.onStationSelected(this.stationByEntityId.get(entityId) ?? null)
    }, ScreenSpaceEventType.LEFT_CLICK)
  }

  render(
    stationLayer: StationLayerResponse,
    gridLayer: SurfaceGridLayerResponse,
  ): void {
    this.clear()
    this.coreBbox = gridLayer.bbox

    for (const feature of gridLayer.features) {
      const positions = feature.geometry.coordinates.flatMap(([longitude, latitude]) => [
        longitude,
        latitude,
        GRID_HEIGHT_M,
      ])
      this.gridSource.entities.add({
        id: feature.id,
        polyline: {
          positions: Cartesian3.fromDegreesArrayHeights(positions),
          width: feature.properties.outer_boundary ? 2.5 : 1,
          material: Color.LIGHTGREEN.withAlpha(
            feature.properties.outer_boundary ? 0.96 : 0.58,
          ),
        },
      })
    }

    for (const feature of stationLayer.features) {
      const [longitude, latitude] = feature.geometry.coordinates
      const entity = this.stationSource.entities.add({
        id: `model-${feature.id}`,
        position: Cartesian3.fromDegrees(longitude, latitude, STATION_HEIGHT_M),
        point: {
          pixelSize: 10,
          color: Color.AQUA,
          outlineColor: Color.BLUE,
          outlineWidth: 2,
          scaleByDistance: new NearFarScalar(800_000, 1, 3_000_000, 0.3),
        },
        label: {
          text: feature.properties.name,
          font: '16px "Microsoft YaHei", sans-serif',
          fillColor: Color.WHITE,
          outlineColor: Color.BLACK,
          outlineWidth: 2,
          style: LabelStyle.FILL_AND_OUTLINE,
          pixelOffset: new Cartesian2(0, -20),
          distanceDisplayCondition: new DistanceDisplayCondition(
            0,
            LABEL_MAXIMUM_DISTANCE_M,
          ),
          show: this.stationLabelsVisible,
        },
      })
      this.stationByEntityId.set(entity.id, feature)
    }
    this.viewer.scene.requestRender()
  }

  clear(): void {
    this.stationSource.entities.removeAll()
    this.gridSource.entities.removeAll()
    this.stationByEntityId.clear()
    this.coreBbox = null
    this.onStationSelected(null)
    this.viewer.scene.requestRender()
  }

  setStationsVisible(visible: boolean): void {
    this.stationSource.show = visible
    this.viewer.scene.requestRender()
  }

  setStationLabelsVisible(visible: boolean): void {
    this.stationLabelsVisible = visible
    for (const entity of this.stationSource.entities.values) {
      if (entity.label) entity.label.show = new ConstantProperty(visible)
    }
    this.viewer.scene.requestRender()
  }

  setGridVisible(visible: boolean): void {
    this.gridSource.show = visible
    this.viewer.scene.requestRender()
  }

  flyToCore(duration = 1.1): boolean {
    if (!this.coreBbox) return false
    const [west, south, east, north] = this.coreBbox
    this.viewer.camera.flyTo({
      destination: Rectangle.fromDegrees(west, south, east, north),
      duration,
    })
    return true
  }

  dispose(): void {
    this.clickHandler.destroy()
    this.viewer.dataSources.remove(this.stationSource, true)
    this.viewer.dataSources.remove(this.gridSource, true)
  }
}

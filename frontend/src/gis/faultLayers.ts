import {
  Cartesian2,
  Cartesian3,
  Color,
  CustomDataSource,
  DistanceDisplayCondition,
  LabelStyle,
  Viewer,
} from 'cesium'

import type {
  BuiltInFaultCategory,
  BuiltInFaultLayerResponse,
  UserFaultFeature,
  UserFaultLayerResponse,
} from '../api/models'
import {
  clipFaultPartsToBoundingBox,
  faultPartMidpoint,
  longestFaultPart,
  type FaultBoundingBox,
  type FaultPart,
} from './faultGeometry'

const FAULT_HEIGHT_M = 50
const FAULT_LABEL_MAXIMUM_DISTANCE_M = 300_000

export const FAULT_RENDER_STYLES = {
  normal: {
    label: '正断层',
    colorCss: '#ffb347',
    widthPx: 2,
  },
  sinistral: {
    label: '左旋走滑断层',
    colorCss: '#ff4fa3',
    widthPx: 2,
  },
  dextral: {
    label: '右旋走滑断层',
    colorCss: '#28c7fa',
    widthPx: 2,
  },
  user: {
    label: '用户断层',
    colorCss: '#69f08d',
    widthPx: 3,
  },
} as const

type FaultSourceKey = BuiltInFaultCategory | 'user'
function userFeatureParts(feature: UserFaultFeature): FaultPart[] {
  return feature.geometry.type === 'LineString'
    ? [feature.geometry.coordinates]
    : feature.geometry.coordinates
}

export class FaultLayerController {
  private readonly viewer: Viewer
  private readonly sources: Record<FaultSourceKey, CustomDataSource>
  private displayBbox: FaultBoundingBox | null = null

  constructor(viewer: Viewer) {
    this.viewer = viewer
    this.sources = {
      normal: new CustomDataSource('faults-normal'),
      sinistral: new CustomDataSource('faults-sinistral'),
      dextral: new CustomDataSource('faults-dextral'),
      user: new CustomDataSource('faults-user'),
    }
    for (const key of ['normal', 'sinistral', 'dextral', 'user'] as const) {
      void viewer.dataSources.add(this.sources[key])
    }
  }

  render(
    builtInLayer: BuiltInFaultLayerResponse,
    userLayer: UserFaultLayerResponse | null,
    displayBbox: FaultBoundingBox,
  ): void {
    this.displayBbox = displayBbox
    this.renderBuiltIn(builtInLayer, displayBbox)
    this.renderUser(userLayer, displayBbox)
  }

  renderBuiltIn(
    layer: BuiltInFaultLayerResponse,
    displayBbox: FaultBoundingBox,
  ): void {
    for (const key of ['normal', 'sinistral', 'dextral'] as const) {
      this.sources[key].entities.removeAll()
      const named = new Set<string>()
      for (const feature of layer.features) {
        if (feature.properties.category !== key) continue
        const parts = clipFaultPartsToBoundingBox(
          [feature.geometry.coordinates],
          displayBbox,
        )
        if (parts.length === 0) continue
        this.addGeometry(key, feature.id, parts)
        const name = feature.properties.name?.trim()
        if (name && !named.has(name)) {
          named.add(name)
          this.addLabel(
            key,
            `${feature.id}-label`,
            name,
            longestFaultPart(parts),
          )
        }
      }
    }
    this.viewer.scene.requestRender()
  }

  renderUser(
    layer: UserFaultLayerResponse | null,
    displayBbox: FaultBoundingBox | null = this.displayBbox,
  ): void {
    this.sources.user.entities.removeAll()
    if (layer && displayBbox) {
      const named = new Set<string>()
      for (const feature of layer.features) {
        const parts = clipFaultPartsToBoundingBox(
          userFeatureParts(feature),
          displayBbox,
        )
        if (parts.length === 0) continue
        this.addGeometry('user', feature.id, parts)
        const name = feature.properties.name.trim()
        if (name && !named.has(name)) {
          named.add(name)
          this.addLabel(
            'user',
            `${feature.id}-label`,
            name,
            longestFaultPart(parts),
          )
        }
      }
    }
    this.viewer.scene.requestRender()
  }

  clear(): void {
    this.displayBbox = null
    for (const source of Object.values(this.sources)) {
      source.entities.removeAll()
    }
    this.viewer.scene.requestRender()
  }

  setVisible(key: FaultSourceKey, visible: boolean): void {
    this.sources[key].show = visible
    this.viewer.scene.requestRender()
  }

  dispose(): void {
    for (const source of Object.values(this.sources)) {
      this.viewer.dataSources.remove(source, true)
    }
  }

  private addGeometry(key: FaultSourceKey, id: string, parts: FaultPart[]): void {
    const style = FAULT_RENDER_STYLES[key]
    const material = Color.fromCssColorString(style.colorCss)
    parts.forEach((part, partIndex) => {
      const positions = part.flatMap(([longitude, latitude]) => [
        longitude,
        latitude,
        FAULT_HEIGHT_M,
      ])
      this.sources[key].entities.add({
        id: `fault-${key}-${id}-part-${partIndex + 1}`,
        polyline: {
          positions: Cartesian3.fromDegreesArrayHeights(positions),
          width: style.widthPx,
          material,
        },
      })
    })
  }

  private addLabel(
    key: FaultSourceKey,
    id: string,
    text: string,
    part: FaultPart,
  ): void {
    const [longitude, latitude] = faultPartMidpoint(part)
    const color = Color.fromCssColorString(FAULT_RENDER_STYLES[key].colorCss)
    this.sources[key].entities.add({
      id: `fault-${key}-${id}`,
      position: Cartesian3.fromDegrees(longitude, latitude, FAULT_HEIGHT_M),
      label: {
        text,
        font: '14px "Microsoft YaHei", sans-serif',
        fillColor: color,
        outlineColor: Color.BLACK,
        outlineWidth: 3,
        style: LabelStyle.FILL_AND_OUTLINE,
        pixelOffset: new Cartesian2(0, -11),
        distanceDisplayCondition: new DistanceDisplayCondition(
          0,
          FAULT_LABEL_MAXIMUM_DISTANCE_M,
        ),
        disableDepthTestDistance: Number.POSITIVE_INFINITY,
      },
    })
  }
}

import {
  BoxGeometry,
  Cartesian2,
  Cartesian3,
  Color,
  ColorGeometryInstanceAttribute,
  CustomDataSource,
  DistanceDisplayCondition,
  Ellipsoid,
  GeometryInstance,
  LabelStyle,
  Matrix3,
  Matrix4,
  PerInstanceColorAppearance,
  Primitive,
  PrimitiveCollection,
  Viewer,
} from 'cesium'

import type {
  ConductorAnalysisResponse,
  ResistivityVolumeResponse,
} from '../api/models'
import { matlabReversedJetColor } from './matlabColormap'
import {
  buildConductiveShellOpacities,
  isSelectedByThresholds,
  opacityForCell,
} from './opacityTransfer'

const CELLS_PER_BATCH = 1_500
const HIGHLIGHT_COLOR = Color.fromCssColorString('#72f5e3')

export interface VolumeRenderSettings {
  highlightedLayerOneBased: number
  conductiveThresholdOhmM: number | null
  resistiveThresholdOhmM: number | null
  hiddenShallowLayerCount: number
  colorMinimumOhmM: number
  colorMaximumOhmM: number
}

export interface VolumeRenderRequest {
  requestId: number
  volume: ResistivityVolumeResponse
  settings: VolumeRenderSettings
}

export interface VolumeRenderProgress {
  requestId: number
  stage: 'preparing' | 'building' | 'compiling'
  candidateCellCount: number
  preparedCellCount: number
  renderedCellCount: number
  filteredCellCount: number
  thresholdHiddenCellCount: number
  shallowHiddenCellCount: number
  completedBatchCount: number
  totalBatchCount: number
  elapsedMs: number
}

export interface VolumeRenderResult {
  requestId: number
  modelId: string
  maximumLayerOneBased: number
  firstVisibleLayerOneBased: number
  visibleLayerCount: number
  highlightedLayerOneBased: number
  highlightedTopDepthM: number
  highlightedBottomDepthM: number
  candidateCellCount: number
  renderedCellCount: number
  filteredCellCount: number
  thresholdHiddenCellCount: number
  shallowHiddenCellCount: number
  conductiveThresholdOhmM: number | null
  resistiveThresholdOhmM: number | null
  hiddenShallowLayerCount: number
  colorMinimumOhmM: number
  colorMaximumOhmM: number
  elapsedMs: number
}

interface HorizontalCellFrame {
  longitudeDeg: number
  latitudeDeg: number
  rotation: Matrix3
}

interface PreparedCell {
  horizontalIndex: number
  valueOhmM: number
  conductiveShellOpacity: number
}

interface RenderedCellRecord {
  id: string
  layerOneBased: number
  horizontalIndex: number
  valueOhmM: number
  primitive: Primitive
}

interface Wgs84Node {
  longitudeDeg: number
  latitudeDeg: number
}

export class ResistivityVolumeController {
  private readonly viewer: Viewer
  private readonly collection: PrimitiveCollection
  private readonly overlaySource = new CustomDataSource('volume-highlight-outline')
  private readonly conductorSource = new CustomDataSource('conductor-candidate-labels')
  private renderToken = 0
  private currentVolume: ResistivityVolumeResponse | null = null
  private currentSettings: VolumeRenderSettings | null = null
  private currentRequestId = 0
  private currentColorMinimumOhmM = 0
  private currentRenderedCellCount = 0
  private currentThresholdHiddenCellCount = 0
  private currentShallowHiddenCellCount = 0
  private currentConductiveShellOpacities: Float32Array[] = []
  private currentConductorAnalysis: ConductorAnalysisResponse | null = null
  private records: RenderedCellRecord[] = []
  private visible = true
  private highlightOutlineVisible = true
  private conductorLabelsVisible = true

  constructor(viewer: Viewer) {
    this.viewer = viewer
    this.collection = viewer.scene.primitives.add(new PrimitiveCollection())
    void viewer.dataSources.add(this.overlaySource)
    void viewer.dataSources.add(this.conductorSource)
  }

  setVisible(visible: boolean): void {
    this.visible = visible
    this.collection.show = visible
    this.overlaySource.show = visible && this.highlightOutlineVisible
    this.conductorSource.show = visible && this.conductorLabelsVisible
    this.viewer.scene.requestRender()
  }

  setHighlightOutlineVisible(visible: boolean): void {
    this.highlightOutlineVisible = visible
    this.overlaySource.show = this.visible && visible
    this.viewer.scene.requestRender()
  }

  setConductorLabelsVisible(visible: boolean): void {
    this.conductorLabelsVisible = visible
    this.conductorSource.show = this.visible && visible
    this.viewer.scene.requestRender()
  }

  clear(): void {
    this.renderToken += 1
    this.collection.removeAll()
    this.overlaySource.entities.removeAll()
    this.conductorSource.entities.removeAll()
    this.currentVolume = null
    this.currentSettings = null
    this.currentRequestId = 0
    this.currentColorMinimumOhmM = 0
    this.currentRenderedCellCount = 0
    this.currentThresholdHiddenCellCount = 0
    this.currentShallowHiddenCellCount = 0
    this.currentConductiveShellOpacities = []
    this.records = []
    this.viewer.scene.requestRender()
  }

  setConductorAnalysis(analysis: ConductorAnalysisResponse | null): void {
    this.currentConductorAnalysis = analysis
    this.renderConductorLabels()
    this.viewer.scene.requestRender()
  }

  async render(
    request: VolumeRenderRequest,
    onProgress: (progress: VolumeRenderProgress) => void,
  ): Promise<VolumeRenderResult | null> {
    this.clear()
    const token = this.renderToken
    const startedAt = performance.now()
    const { volume, settings } = request
    validateRequest(volume, settings)

    const candidateCellCount = volume.total_cell_count
    const progress: VolumeRenderProgress = {
      requestId: request.requestId,
      stage: 'preparing',
      candidateCellCount,
      preparedCellCount: 0,
      renderedCellCount: 0,
      filteredCellCount: 0,
      thresholdHiddenCellCount: 0,
      shallowHiddenCellCount: 0,
      completedBatchCount: 0,
      totalBatchCount: 0,
      elapsedMs: 0,
    }
    onProgress({ ...progress })

    const frames = await buildHorizontalFrames(volume, () => token !== this.renderToken)
    if (!frames) return null

    const preparedLayers: PreparedCell[][] = []
    const colorMinimum = settings.colorMinimumOhmM
    const conductiveShellOpacities = buildConductiveShellOpacities({
      valuesByLayer: volume.layers.map((layer) => layer.resistivity_ohm_m),
      horizontalCellShape: volume.grid.cell_shape,
      hiddenShallowLayerCount: settings.hiddenShallowLayerCount,
      colorMinimumOhmM: colorMinimum,
      colorMaximumOhmM: settings.colorMaximumOhmM,
      conductiveThresholdOhmM: settings.conductiveThresholdOhmM,
      resistiveThresholdOhmM: settings.resistiveThresholdOhmM,
    })
    for (const layer of volume.layers) {
      const prepared: PreparedCell[] = []
      const shallowHidden =
        layer.layer_one_based <= settings.hiddenShallowLayerCount
      for (let index = 0; index < layer.resistivity_ohm_m.length; index += 1) {
        const value = layer.resistivity_ohm_m[index]
        if (shallowHidden) {
          progress.shallowHiddenCellCount += 1
          progress.filteredCellCount += 1
        } else if (
          isSelectedByThresholds(
            value,
            settings.conductiveThresholdOhmM,
            settings.resistiveThresholdOhmM,
          )
        ) {
          prepared.push({
            horizontalIndex: index,
            valueOhmM: value,
            conductiveShellOpacity:
              conductiveShellOpacities[layer.layer_one_based - 1][index],
          })
        } else {
          progress.thresholdHiddenCellCount += 1
          progress.filteredCellCount += 1
        }

        progress.preparedCellCount += 1
        if (progress.preparedCellCount % 8_000 === 0) {
          progress.elapsedMs = performance.now() - startedAt
          onProgress({ ...progress })
          await nextAnimationFrame()
          if (token !== this.renderToken) return null
        }
      }
      preparedLayers.push(prepared)
    }

    const renderedCellCount = candidateCellCount - progress.filteredCellCount
    progress.totalBatchCount = preparedLayers.reduce(
      (total, cells) => total + Math.ceil(cells.length / CELLS_PER_BATCH),
      0,
    )
    progress.stage = 'building'
    progress.elapsedMs = performance.now() - startedAt
    onProgress({ ...progress })

    const primitives: Primitive[] = []
    const nextRecords: RenderedCellRecord[] = []
    for (let layerIndex = 0; layerIndex < volume.layers.length; layerIndex += 1) {
      const layer = volume.layers[layerIndex]
      const prepared = preparedLayers[layerIndex]
      const depthMidpointM = (layer.top_depth_m + layer.bottom_depth_m) / 2
      const geometry = BoxGeometry.fromDimensions({
        dimensions: new Cartesian3(
          volume.grid.easting_cell_width_m,
          volume.grid.northing_cell_width_m,
          layer.thickness_m,
        ),
        vertexFormat: PerInstanceColorAppearance.VERTEX_FORMAT,
      })
      for (let offset = 0; offset < prepared.length; offset += CELLS_PER_BATCH) {
        const batch = prepared.slice(offset, offset + CELLS_PER_BATCH)
        const batchMetadata = batch.map((cell) => {
          const frame = frames[cell.horizontalIndex]
          const id = `volume-${request.requestId}-${layer.layer_one_based}-${cell.horizontalIndex}`
          const translation = Cartesian3.fromDegrees(
            frame.longitudeDeg,
            frame.latitudeDeg,
            -depthMidpointM,
          )
          return {
            cell,
            id,
            instance: new GeometryInstance({
              id,
              geometry,
              modelMatrix: Matrix4.fromRotationTranslation(
                frame.rotation,
                translation,
              ),
              attributes: {
                color: ColorGeometryInstanceAttribute.fromColor(
                  colorForValue(
                    cell.valueOhmM,
                    colorMinimum,
                    settings.colorMaximumOhmM,
                    opacityForCell({
                      valueOhmM: cell.valueOhmM,
                      colorMinimumOhmM: colorMinimum,
                      colorMaximumOhmM: settings.colorMaximumOhmM,
                      conductiveThresholdOhmM:
                        settings.conductiveThresholdOhmM,
                      resistiveThresholdOhmM: settings.resistiveThresholdOhmM,
                      conductiveShellOpacity: cell.conductiveShellOpacity,
                    }),
                  ),
                ),
              },
            }),
          }
        })

        const primitive = this.collection.add(
          new Primitive({
            geometryInstances: batchMetadata.map((item) => item.instance),
            appearance: new PerInstanceColorAppearance({
              closed: true,
              flat: true,
              translucent: true,
            }),
            allowPicking: false,
            asynchronous: true,
            compressVertices: true,
            releaseGeometryInstances: true,
            vertexCacheOptimize: true,
          }),
        )
        primitives.push(primitive)
        for (const item of batchMetadata) {
          const record: RenderedCellRecord = {
            id: item.id,
            layerOneBased: layer.layer_one_based,
            horizontalIndex: item.cell.horizontalIndex,
            valueOhmM: item.cell.valueOhmM,
            primitive,
          }
          nextRecords.push(record)
        }

        progress.completedBatchCount += 1
        progress.renderedCellCount += batch.length
        progress.elapsedMs = performance.now() - startedAt
        onProgress({ ...progress })
        this.viewer.scene.requestRender()
        await nextAnimationFrame()
        if (token !== this.renderToken) return null
      }
    }

    progress.stage = 'compiling'
    progress.elapsedMs = performance.now() - startedAt
    onProgress({ ...progress })
    let lastProgressAt = 0
    while (primitives.some((primitive) => !primitive.ready)) {
      this.viewer.scene.requestRender()
      await nextAnimationFrame()
      if (token !== this.renderToken) return null
      const now = performance.now()
      if (now - lastProgressAt >= 250) {
        progress.elapsedMs = now - startedAt
        onProgress({ ...progress })
        lastProgressAt = now
      }
    }

    this.currentVolume = volume
    this.currentSettings = { ...settings }
    this.currentRequestId = request.requestId
    this.currentColorMinimumOhmM = colorMinimum
    this.currentRenderedCellCount = renderedCellCount
    this.currentThresholdHiddenCellCount = progress.thresholdHiddenCellCount
    this.currentShallowHiddenCellCount = progress.shallowHiddenCellCount
    this.currentConductiveShellOpacities = conductiveShellOpacities
    this.records = nextRecords
    this.renderHighlightOutline(volume, settings.highlightedLayerOneBased)
    this.renderConductorLabels()
    this.viewer.scene.requestRender()
    return this.createResult(performance.now() - startedAt)
  }

  updatePresentation(settings: VolumeRenderSettings): VolumeRenderResult {
    const volume = this.currentVolume
    const previous = this.currentSettings
    if (!volume || !previous) {
      throw new Error('地下模型尚未完成绘制，不能更新显示参数。')
    }
    validateRequest(volume, settings)
    if (
      previous.hiddenShallowLayerCount !== settings.hiddenShallowLayerCount ||
      previous.conductiveThresholdOhmM !== settings.conductiveThresholdOhmM ||
      previous.resistiveThresholdOhmM !== settings.resistiveThresholdOhmM
    ) {
      throw new Error('阈值或隐藏浅表层变化后需要从缓存数据重建地下模型。')
    }
    const startedAt = performance.now()
    const colorMinimum = settings.colorMinimumOhmM

    const colorScaleChanged =
      previous.colorMaximumOhmM !== settings.colorMaximumOhmM ||
      this.currentColorMinimumOhmM !== colorMinimum
    const highlightChanged =
      previous.highlightedLayerOneBased !== settings.highlightedLayerOneBased
    if (colorScaleChanged) {
      this.currentConductiveShellOpacities = buildConductiveShellOpacities({
        valuesByLayer: volume.layers.map((layer) => layer.resistivity_ohm_m),
        horizontalCellShape: volume.grid.cell_shape,
        hiddenShallowLayerCount: settings.hiddenShallowLayerCount,
        colorMinimumOhmM: colorMinimum,
        colorMaximumOhmM: settings.colorMaximumOhmM,
        conductiveThresholdOhmM: settings.conductiveThresholdOhmM,
        resistiveThresholdOhmM: settings.resistiveThresholdOhmM,
      })
      for (const record of this.records) {
        this.updateRecordColor(record, settings, colorMinimum)
      }
    }

    this.currentSettings = { ...settings }
    this.currentColorMinimumOhmM = colorMinimum
    this.currentRenderedCellCount = this.records.length
    if (highlightChanged) {
      this.renderHighlightOutline(volume, settings.highlightedLayerOneBased)
    }
    if (highlightChanged) this.renderConductorLabels()
    this.viewer.scene.requestRender()
    return this.createResult(performance.now() - startedAt)
  }

  dispose(): void {
    this.renderToken += 1
    this.viewer.dataSources.remove(this.overlaySource, true)
    this.viewer.dataSources.remove(this.conductorSource, true)
    this.viewer.scene.primitives.remove(this.collection)
  }

  private updateRecordColor(
    record: RenderedCellRecord,
    settings: VolumeRenderSettings,
    colorMinimum: number,
  ): void {
    const attributes = record.primitive.getGeometryInstanceAttributes(record.id)
    const volume = this.currentVolume
    if (!volume) throw new Error('地下模型显示状态不存在。')
    attributes.color = ColorGeometryInstanceAttribute.toValue(
      colorForValue(
        record.valueOhmM,
        colorMinimum,
        settings.colorMaximumOhmM,
        opacityForCell({
          valueOhmM: record.valueOhmM,
          colorMinimumOhmM: colorMinimum,
          colorMaximumOhmM: settings.colorMaximumOhmM,
          conductiveThresholdOhmM: settings.conductiveThresholdOhmM,
          resistiveThresholdOhmM: settings.resistiveThresholdOhmM,
          conductiveShellOpacity:
            this.currentConductiveShellOpacities[record.layerOneBased - 1]?.[
              record.horizontalIndex
            ] ?? 1,
        }),
      ),
      attributes.color as Uint8Array,
    )
  }

  private createResult(elapsedMs: number): VolumeRenderResult {
    const volume = this.currentVolume
    const settings = this.currentSettings
    if (!volume || !settings) throw new Error('地下模型显示状态不存在。')
    const highlightedLayer = volume.layers[settings.highlightedLayerOneBased - 1]
    return {
      requestId: this.currentRequestId,
      modelId: volume.model_id,
      maximumLayerOneBased: volume.maximum_layer_one_based,
      firstVisibleLayerOneBased: settings.hiddenShallowLayerCount + 1,
      visibleLayerCount:
        volume.maximum_layer_one_based - settings.hiddenShallowLayerCount,
      highlightedLayerOneBased: settings.highlightedLayerOneBased,
      highlightedTopDepthM: highlightedLayer.top_depth_m,
      highlightedBottomDepthM: highlightedLayer.bottom_depth_m,
      candidateCellCount: volume.total_cell_count,
      renderedCellCount: this.currentRenderedCellCount,
      filteredCellCount: volume.total_cell_count - this.currentRenderedCellCount,
      thresholdHiddenCellCount: this.currentThresholdHiddenCellCount,
      shallowHiddenCellCount: this.currentShallowHiddenCellCount,
      conductiveThresholdOhmM: settings.conductiveThresholdOhmM,
      resistiveThresholdOhmM: settings.resistiveThresholdOhmM,
      hiddenShallowLayerCount: settings.hiddenShallowLayerCount,
      colorMinimumOhmM: this.currentColorMinimumOhmM,
      colorMaximumOhmM: settings.colorMaximumOhmM,
      elapsedMs,
    }
  }

  private renderHighlightOutline(
    volume: ResistivityVolumeResponse,
    highlightedLayerOneBased: number,
  ): void {
    this.overlaySource.entities.removeAll()
    const [northingNodeCount, eastingNodeCount] = volume.grid.node_shape
    const southWest = nodeAt(volume, 0, 0)
    const southEast = nodeAt(volume, 0, eastingNodeCount - 1)
    const northWest = nodeAt(volume, northingNodeCount - 1, 0)
    const northEast = nodeAt(
      volume,
      northingNodeCount - 1,
      eastingNodeCount - 1,
    )
    const highlightedLayer = volume.layers[highlightedLayerOneBased - 1]
    this.addLayerOutline(
      [southWest, southEast, northEast, northWest],
      highlightedLayer.top_depth_m,
      highlightedLayer.bottom_depth_m,
    )
  }

  private addLayerOutline(
    corners: Wgs84Node[],
    topDepthM: number,
    bottomDepthM: number,
  ): void {
    const top = corners.map((corner) =>
      Cartesian3.fromDegrees(corner.longitudeDeg, corner.latitudeDeg, -topDepthM),
    )
    const bottom = corners.map((corner) =>
      Cartesian3.fromDegrees(
        corner.longitudeDeg,
        corner.latitudeDeg,
        -bottomDepthM,
      ),
    )
    for (let index = 0; index < 4; index += 1) {
      const next = (index + 1) % 4
      this.addSegment(`highlight-top-${index}`, top[index], top[next], HIGHLIGHT_COLOR, 4)
      this.addSegment(
        `highlight-bottom-${index}`,
        bottom[index],
        bottom[next],
        HIGHLIGHT_COLOR,
        4,
      )
      this.addSegment(
        `highlight-side-${index}`,
        top[index],
        bottom[index],
        HIGHLIGHT_COLOR,
        4,
      )
    }
  }

  private addSegment(
    id: string,
    start: Cartesian3,
    end: Cartesian3,
    color: Color,
    width: number,
  ): void {
    this.overlaySource.entities.add({
      id,
      polyline: {
        positions: [start, end],
        width,
        material: color,
        depthFailMaterial: color.withAlpha(Math.max(0.72, color.alpha)),
      },
    })
  }

  private renderConductorLabels(): void {
    this.conductorSource.entities.removeAll()
    const analysis = this.currentConductorAnalysis
    const settings = this.currentSettings
    const volume = this.currentVolume
    if (!analysis || !settings || !volume) return
    const firstVisibleLayer = settings.hiddenShallowLayerCount + 1
    for (const candidate of analysis.candidates) {
      if (
        candidate.bottom_layer_one_based < firstVisibleLayer ||
        candidate.top_layer_one_based > volume.maximum_layer_one_based
      ) {
        continue
      }
      this.conductorSource.entities.add({
        id: `conductor-${candidate.display_id}`,
        position: Cartesian3.fromDegrees(
          candidate.label_position.longitude_deg,
          candidate.label_position.latitude_deg,
          -candidate.label_position.depth_m,
        ),
        label: {
          text: candidate.display_id,
          font: 'bold 18px "Microsoft YaHei", sans-serif',
          fillColor: Color.BLACK,
          style: LabelStyle.FILL,
          showBackground: true,
          backgroundColor: Color.WHITE.withAlpha(0.92),
          backgroundPadding: new Cartesian2(8, 5),
          pixelOffset: new Cartesian2(0, -12),
          distanceDisplayCondition: new DistanceDisplayCondition(0, 4_000_000),
          disableDepthTestDistance: Number.POSITIVE_INFINITY,
        },
      })
    }
  }

}

function validateRequest(
  volume: ResistivityVolumeResponse,
  settings: VolumeRenderSettings,
): void {
  if (
    settings.highlightedLayerOneBased < 1 ||
    settings.highlightedLayerOneBased > volume.maximum_layer_one_based
  ) {
    throw new Error(
      `高亮层必须位于 1～${volume.maximum_layer_one_based} 层。`,
    )
  }
  if (
    !Number.isInteger(settings.hiddenShallowLayerCount) ||
    settings.hiddenShallowLayerCount < 0 ||
    settings.hiddenShallowLayerCount >= volume.maximum_layer_one_based
  ) {
    throw new Error(
      `隐藏浅表层数必须位于 0～${volume.maximum_layer_one_based - 1}。`,
    )
  }
  if (
    settings.highlightedLayerOneBased <= settings.hiddenShallowLayerCount
  ) {
    throw new Error(
      `高亮层必须位于第 ${settings.hiddenShallowLayerCount + 1}～${volume.maximum_layer_one_based} 层。`,
    )
  }
  if (!(settings.colorMinimumOhmM > 0)) {
    throw new Error('色带最小值必须大于 0 Ω·m。')
  }
  if (!(settings.colorMaximumOhmM > settings.colorMinimumOhmM)) {
    throw new Error(
      `色带最大值必须大于最小值 ${settings.colorMinimumOhmM} Ω·m。`,
    )
  }
  if (
    settings.conductiveThresholdOhmM !== null &&
    !(settings.conductiveThresholdOhmM > 0)
  ) {
    throw new Error('高导上限必须大于 0 Ω·m。')
  }
  if (
    settings.resistiveThresholdOhmM !== null &&
    !(settings.resistiveThresholdOhmM > 0)
  ) {
    throw new Error('高阻下限必须大于 0 Ω·m。')
  }
  if (
    settings.conductiveThresholdOhmM !== null &&
    settings.resistiveThresholdOhmM !== null &&
    settings.conductiveThresholdOhmM >= settings.resistiveThresholdOhmM
  ) {
    throw new Error('高导上限必须小于高阻下限。')
  }
}

async function buildHorizontalFrames(
  volume: ResistivityVolumeResponse,
  isCancelled: () => boolean,
): Promise<HorizontalCellFrame[] | null> {
  const [northingCellCount, eastingCellCount] = volume.grid.cell_shape
  const frames: HorizontalCellFrame[] = []

  function nodeCartesian(northing: number, easting: number): Cartesian3 {
    const node = nodeAt(volume, northing, easting)
    return Cartesian3.fromDegrees(node.longitudeDeg, node.latitudeDeg)
  }

  for (let northing = 0; northing < northingCellCount; northing += 1) {
    for (let easting = 0; easting < eastingCellCount; easting += 1) {
      const southWest = nodeCartesian(northing, easting)
      const southEast = nodeCartesian(northing, easting + 1)
      const northWest = nodeCartesian(northing + 1, easting)
      const northEast = nodeCartesian(northing + 1, easting + 1)
      const southMidpoint = midpoint(southWest, southEast)
      const northMidpoint = midpoint(northWest, northEast)
      const westMidpoint = midpoint(southWest, northWest)
      const eastMidpoint = midpoint(southEast, northEast)
      const center = midpoint(southMidpoint, northMidpoint)
      const up = Ellipsoid.WGS84.geodeticSurfaceNormal(center, new Cartesian3())
      const xAxis = tangentDirection(westMidpoint, eastMidpoint, up)
      let yAxis = tangentDirection(southMidpoint, northMidpoint, up, xAxis)
      const handedness = Cartesian3.dot(
        Cartesian3.cross(xAxis, yAxis, new Cartesian3()),
        up,
      )
      if (handedness < 0) yAxis = Cartesian3.negate(yAxis, new Cartesian3())
      const rotation = Matrix3.clone(Matrix3.IDENTITY)
      Matrix3.setColumn(rotation, 0, xAxis, rotation)
      Matrix3.setColumn(rotation, 1, yAxis, rotation)
      Matrix3.setColumn(rotation, 2, up, rotation)
      const cartographic = Ellipsoid.WGS84.cartesianToCartographic(center)
      frames.push({
        longitudeDeg: (cartographic.longitude * 180) / Math.PI,
        latitudeDeg: (cartographic.latitude * 180) / Math.PI,
        rotation,
      })
    }

    if ((northing + 1) % 8 === 0) {
      await nextAnimationFrame()
      if (isCancelled()) return null
    }
  }
  return frames
}

function nodeAt(
  volume: ResistivityVolumeResponse,
  northing: number,
  easting: number,
): Wgs84Node {
  const eastingNodeCount = volume.grid.node_shape[1]
  const index = northing * eastingNodeCount + easting
  return {
    longitudeDeg: volume.grid.node_longitude_deg[index],
    latitudeDeg: volume.grid.node_latitude_deg[index],
  }
}

function midpoint(left: Cartesian3, right: Cartesian3): Cartesian3 {
  return Cartesian3.multiplyByScalar(
    Cartesian3.add(left, right, new Cartesian3()),
    0.5,
    new Cartesian3(),
  )
}

function tangentDirection(
  start: Cartesian3,
  end: Cartesian3,
  up: Cartesian3,
  perpendicularTo?: Cartesian3,
): Cartesian3 {
  const result = Cartesian3.subtract(end, start, new Cartesian3())
  subtractProjection(result, up)
  if (perpendicularTo) subtractProjection(result, perpendicularTo)
  return Cartesian3.normalize(result, result)
}

function subtractProjection(vector: Cartesian3, axis: Cartesian3): void {
  const projection = Cartesian3.multiplyByScalar(
    axis,
    Cartesian3.dot(vector, axis),
    new Cartesian3(),
  )
  Cartesian3.subtract(vector, projection, vector)
}

function colorForValue(
  value: number,
  minimum: number,
  maximum: number,
  alpha: number,
): Color {
  const [red, green, blue] = matlabReversedJetColor(value, minimum, maximum)
  return new Color(red, green, blue, alpha)
}

function nextAnimationFrame(): Promise<void> {
  return new Promise((resolve) => requestAnimationFrame(() => resolve()))
}

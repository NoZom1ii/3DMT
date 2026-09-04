<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import type { Viewer } from 'cesium'

import type {
  BuiltInFaultLayerResponse,
  ConductorAnalysisResponse,
  StationFeature,
  StationLayerResponse,
  SurfaceGridLayerResponse,
  UserFaultLayerResponse,
} from '../api/models'
import {
  createMtViewer,
  flyToStudyArea,
  setGlobeOpacity,
} from '../gis/createViewer'
import {
  applyBasemap,
  type BasemapSettings,
} from '../gis/basemaps'
import { ModelLayerController } from '../gis/modelLayers'
import { FaultLayerController } from '../gis/faultLayers'
import {
  ResistivityVolumeController,
  type VolumeRenderProgress,
  type VolumeRenderRequest,
  type VolumeRenderResult,
  type VolumeRenderSettings,
} from '../gis/resistivityVolume'

const props = defineProps<{
  opacity: number
  stationsVisible: boolean
  stationLabelsVisible: boolean
  surfaceGridVisible: boolean
  highlightOutlineVisible: boolean
  volumeVisible: boolean
  conductorLabelsVisible: boolean
  basemapSettings: BasemapSettings
  normalFaultsVisible: boolean
  sinistralFaultsVisible: boolean
  dextralFaultsVisible: boolean
  userFaultsVisible: boolean
}>()

const emit = defineEmits<{
  ready: []
  error: [message: string]
  basemapError: [message: string]
  stationSelected: [station: StationFeature | null]
  volumeProgress: [progress: VolumeRenderProgress]
  volumeRendered: [result: VolumeRenderResult]
  volumeRenderError: [requestId: number, message: string]
}>()

const container = ref<HTMLElement | null>(null)
let viewer: Viewer | undefined
let layerController: ModelLayerController | undefined
let faultController: FaultLayerController | undefined
let volumeController: ResistivityVolumeController | undefined
let isDisposed = false
let removeRenderErrorListener: (() => void) | undefined
let pendingLayers: {
  stations: StationLayerResponse
  grid: SurfaceGridLayerResponse
} | null = null
let pendingFaultLayers: {
  builtIn: BuiltInFaultLayerResponse
  user: UserFaultLayerResponse | null
  displayBbox: SurfaceGridLayerResponse['bbox']
} | null = null
let pendingVolumeRequest: VolumeRenderRequest | null = null
let pendingConductorAnalysis: ConductorAnalysisResponse | null = null
let activeVolumeRequestId = 0

function flyHome(): void {
  if (layerController?.flyToCore()) return
  if (viewer) {
    flyToStudyArea(viewer)
  }
}

function applyLayerVisibility(): void {
  layerController?.setStationsVisible(props.stationsVisible)
  layerController?.setStationLabelsVisible(props.stationLabelsVisible)
  layerController?.setGridVisible(props.surfaceGridVisible)
  faultController?.setVisible('normal', props.normalFaultsVisible)
  faultController?.setVisible('sinistral', props.sinistralFaultsVisible)
  faultController?.setVisible('dextral', props.dextralFaultsVisible)
  faultController?.setVisible('user', props.userFaultsVisible)
  volumeController?.setVisible(props.volumeVisible)
  volumeController?.setHighlightOutlineVisible(props.highlightOutlineVisible)
  volumeController?.setConductorLabelsVisible(props.conductorLabelsVisible)
}

function applyCurrentBasemap(): void {
  if (!viewer) return
  try {
    applyBasemap(viewer, props.basemapSettings, (message) => {
      emit('basemapError', message)
    })
    emit('basemapError', '')
  } catch (error) {
    emit(
      'basemapError',
      error instanceof Error ? error.message : '地图源配置无效。',
    )
  }
}

function setModelLayers(
  stations: StationLayerResponse,
  grid: SurfaceGridLayerResponse,
): void {
  pendingLayers = { stations, grid }
  if (!layerController) return
  layerController.render(stations, grid)
  applyLayerVisibility()
  layerController.flyToCore()
}

function setFaultLayers(
  builtIn: BuiltInFaultLayerResponse,
  user: UserFaultLayerResponse | null,
  displayBbox: SurfaceGridLayerResponse['bbox'],
): void {
  pendingFaultLayers = { builtIn, user, displayBbox }
  if (!faultController) return
  faultController.render(builtIn, user, displayBbox)
  applyLayerVisibility()
}

function setUserFaultLayer(user: UserFaultLayerResponse | null): void {
  if (pendingFaultLayers) pendingFaultLayers = { ...pendingFaultLayers, user }
  faultController?.renderUser(user)
  applyLayerVisibility()
}

function clearModelLayers(): void {
  pendingLayers = null
  pendingFaultLayers = null
  pendingVolumeRequest = null
  pendingConductorAnalysis = null
  activeVolumeRequestId += 1
  layerController?.clear()
  faultController?.clear()
  volumeController?.clear()
  volumeController?.setConductorAnalysis(null)
}

function setConductorAnalysis(analysis: ConductorAnalysisResponse | null): void {
  pendingConductorAnalysis = analysis
  volumeController?.setConductorAnalysis(analysis)
}

function setResistivityVolume(request: VolumeRenderRequest): void {
  pendingVolumeRequest = request
  activeVolumeRequestId = request.requestId
  if (volumeController) void runVolumeRender(request)
}

function updateResistivityPresentation(
  settings: VolumeRenderSettings,
): VolumeRenderResult | null {
  if (!volumeController) return null
  return volumeController.updatePresentation(settings)
}

async function runVolumeRender(request: VolumeRenderRequest): Promise<void> {
  if (!volumeController) return
  try {
    const result = await volumeController.render(request, (progress) => {
      if (activeVolumeRequestId === request.requestId) {
        emit('volumeProgress', progress)
      }
    })
    if (result && activeVolumeRequestId === request.requestId) {
      volumeController.setVisible(props.volumeVisible)
      activeVolumeRequestId = 0
      emit('volumeRendered', result)
    }
  } catch (error) {
    if (activeVolumeRequestId !== request.requestId) return
    const message = error instanceof Error ? error.message : '地下模型渲染失败。'
    activeVolumeRequestId = 0
    emit('volumeRenderError', request.requestId, message)
  }
}

watch(
  () => props.opacity,
  (opacity) => {
    if (viewer) {
      setGlobeOpacity(viewer, opacity)
    }
  },
)

watch(
  () => props.normalFaultsVisible,
  (visible) => faultController?.setVisible('normal', visible),
)

watch(
  () => props.sinistralFaultsVisible,
  (visible) => faultController?.setVisible('sinistral', visible),
)

watch(
  () => props.dextralFaultsVisible,
  (visible) => faultController?.setVisible('dextral', visible),
)

watch(
  () => props.userFaultsVisible,
  (visible) => faultController?.setVisible('user', visible),
)

watch(
  () => props.stationsVisible,
  (visible) => layerController?.setStationsVisible(visible),
)

watch(
  () => props.stationLabelsVisible,
  (visible) => layerController?.setStationLabelsVisible(visible),
)

watch(
  () => props.surfaceGridVisible,
  (visible) => layerController?.setGridVisible(visible),
)

watch(
  () => props.highlightOutlineVisible,
  (visible) => volumeController?.setHighlightOutlineVisible(visible),
)

watch(
  () => props.basemapSettings,
  () => applyCurrentBasemap(),
  { deep: true },
)

watch(
  () => props.volumeVisible,
  (visible) => volumeController?.setVisible(visible),
)

watch(
  () => props.conductorLabelsVisible,
  (visible) => volumeController?.setConductorLabelsVisible(visible),
)

onMounted(async () => {
  if (!container.value) return

  try {
    const nextViewer = await createMtViewer(container.value)
    if (isDisposed) {
      nextViewer.destroy()
      return
    }

    viewer = nextViewer
    removeRenderErrorListener = viewer.scene.renderError.addEventListener(
      (_scene, error) => {
        const message = error instanceof Error ? error.message : String(error)
        if (activeVolumeRequestId > 0) {
          const failedRequestId = activeVolumeRequestId
          activeVolumeRequestId = 0
          volumeController?.clear()
          emit('volumeRenderError', failedRequestId, message)
        }
        emit('error', message)
      },
    )
    setGlobeOpacity(viewer, props.opacity)
    applyCurrentBasemap()
    layerController = new ModelLayerController(viewer, (station) => {
      emit('stationSelected', station)
    })
    faultController = new FaultLayerController(viewer)
    volumeController = new ResistivityVolumeController(viewer)
    volumeController.setConductorAnalysis(pendingConductorAnalysis)
    volumeController.setConductorLabelsVisible(props.conductorLabelsVisible)
    volumeController.setHighlightOutlineVisible(props.highlightOutlineVisible)
    if (pendingLayers) {
      layerController.render(pendingLayers.stations, pendingLayers.grid)
      applyLayerVisibility()
      layerController.flyToCore()
    }
    if (pendingFaultLayers) {
      faultController.render(
        pendingFaultLayers.builtIn,
        pendingFaultLayers.user,
        pendingFaultLayers.displayBbox,
      )
      applyLayerVisibility()
    }
    if (pendingVolumeRequest) {
      void runVolumeRender(pendingVolumeRequest)
    }
    emit('ready')
  } catch (error) {
    const message = error instanceof Error ? error.message : 'Cesium 初始化失败'
    emit('error', message)
  }
})

onBeforeUnmount(() => {
  isDisposed = true
  removeRenderErrorListener?.()
  layerController?.dispose()
  layerController = undefined
  faultController?.dispose()
  faultController = undefined
  volumeController?.dispose()
  volumeController = undefined
  if (viewer && !viewer.isDestroyed()) {
    viewer.destroy()
  }
})

defineExpose({
  clearModelLayers,
  flyHome,
  setModelLayers,
  setFaultLayers,
  setUserFaultLayer,
  setConductorAnalysis,
  setResistivityVolume,
  updateResistivityPresentation,
})
</script>

<template>
  <div ref="container" class="cesium-host" aria-label="三维地球视图"></div>
</template>

<style scoped>
.cesium-host {
  width: 100%;
  height: 100%;
  min-width: 0;
  min-height: 0;
}
</style>

<script setup lang="ts">
import { computed, nextTick, onMounted, ref } from 'vue'

import type {
  BuiltInFaultCategory,
  BuiltInFaultLayerResponse,
  ConductorAnalysisResponse,
  CurrentModelSummary,
  ResistivityVolumeResponse,
  StationFeature,
  StationLayerResponse,
  SurfaceGridLayerResponse,
  UserFaultFiles,
  UserFaultLayerResponse,
} from './api/models'
import {
  clearCurrentUserFaults,
  clearCurrentModel,
  fetchBuiltInFaults,
  fetchConductorAnalysis,
  fetchCurrentModel,
  fetchCurrentUserFaults,
  fetchResistivityVolume,
  fetchStationLayer,
  fetchSurfaceGridLayer,
  loadModelFiles,
  loadUserFaultFiles,
} from './api/models'
import CesiumView from './components/CesiumView.vue'
import ColorLegend from './components/ColorLegend.vue'
import FaultLegend from './components/FaultLegend.vue'
import LayerPanel from './components/LayerPanel.vue'
import MapToolbar from './components/MapToolbar.vue'
import PropertyPanel from './components/PropertyPanel.vue'
import StatusBar from './components/StatusBar.vue'
import type { VolumeControlApplyRequest } from './components/VolumeControls.vue'
import type {
  VolumeRenderProgress,
  VolumeRenderResult,
  VolumeRenderSettings,
} from './gis/resistivityVolume'
import {
  MATLAB_COLOR_MAXIMUM_OHM_M,
  MATLAB_COLOR_MINIMUM_OHM_M,
} from './gis/matlabColormap'
import { clipFaultPartsToBoundingBox } from './gis/faultGeometry'
import {
  BASEMAP_OPTIONS,
  loadBasemapSettings,
  saveBasemapSettings,
  type BasemapSettings,
} from './gis/basemaps'

const cesiumView = ref<InstanceType<typeof CesiumView> | null>(null)
const earthOpacity = ref(1)
const viewerReady = ref(false)
const viewerError = ref('')
const currentModel = ref<CurrentModelSummary | null>(null)
const modelLoading = ref(false)
const spatialLoading = ref(false)
const spatialReady = ref(false)
const stationLayer = ref<StationLayerResponse | null>(null)
const surfaceGridLayer = ref<SurfaceGridLayerResponse | null>(null)
const selectedStation = ref<StationFeature | null>(null)
const stationsVisible = ref(true)
const stationLabelsVisible = ref(true)
const surfaceGridVisible = ref(true)
const highlightOutlineVisible = ref(true)
const builtInFaultLayer = ref<BuiltInFaultLayerResponse | null>(null)
const normalFaultsVisible = ref(true)
const sinistralFaultsVisible = ref(true)
const dextralFaultsVisible = ref(true)
const userFaultsVisible = ref(true)
const userFaultLayer = ref<UserFaultLayerResponse | null>(null)
const userFaultLoading = ref(false)
const userFaultMessage = ref('请先加载 MT 模型，再选择完整的同名文件组。')
const userFaultError = ref('')
const conductorAnalysis = ref<ConductorAnalysisResponse | null>(null)
const conductorLabelsVisible = ref(true)
const volumeData = ref<ResistivityVolumeResponse | null>(null)
const volumeVisible = ref(true)
const volumeLoading = ref(false)
const volumeReady = ref(false)
const volumeProgress = ref<VolumeRenderProgress | null>(null)
const volumeResult = ref<VolumeRenderResult | null>(null)
const volumeSettings = ref<VolumeRenderSettings | null>(null)
const colorScaleRange = ref<{
  minimumOhmM: number
  maximumOhmM: number
} | null>(null)
const volumeError = ref('')
const loadMessage = ref('正在检查本机后端…')
const loadError = ref('')
const basemapSettings = ref<BasemapSettings>(loadBasemapSettings())
const basemapStatus = ref(`${BASEMAP_OPTIONS.find((option) => option.id === basemapSettings.value.id)?.label ?? '内置网格地球'}配置已恢复。`)
const basemapError = ref('')
let volumeRequestSequence = 0
let opacityAdjustedModelId: string | null = null

const workspaceName = computed(
  () => currentModel.value?.files.rho.name ?? '尚未加载反演模型',
)
const builtInFaultDisplayCounts = computed<Record<
  BuiltInFaultCategory,
  number
> | null>(() => {
  const layer = builtInFaultLayer.value
  const displayBbox = surfaceGridLayer.value?.bbox
  if (!layer || !displayBbox) return null
  const counts: Record<BuiltInFaultCategory, number> = {
    normal: 0,
    sinistral: 0,
    dextral: 0,
  }
  for (const feature of layer.features) {
    const visibleParts = clipFaultPartsToBoundingBox(
      [feature.geometry.coordinates],
      displayBbox,
    )
    if (visibleParts.length > 0) counts[feature.properties.category] += 1
  }
  return counts
})
const builtInFaultDisplayCount = computed(() =>
  builtInFaultDisplayCounts.value
    ? Object.values(builtInFaultDisplayCounts.value).reduce(
        (sum, count) => sum + count,
        0,
      )
    : 0,
)
const userFaultDisplaySummary = computed(() => {
  const layer = userFaultLayer.value
  const displayBbox = surfaceGridLayer.value?.bbox
  if (!layer || !displayBbox) return null
  let featureCount = 0
  let partCount = 0
  for (const feature of layer.features) {
    const sourceParts =
      feature.geometry.type === 'LineString'
        ? [feature.geometry.coordinates]
        : feature.geometry.coordinates
    const visibleParts = clipFaultPartsToBoundingBox(sourceParts, displayBbox)
    if (visibleParts.length === 0) continue
    featureCount += 1
    partCount += visibleParts.length
  }
  return { featureCount, partCount }
})
function handleViewerReady(): void {
  viewerReady.value = true
  viewerError.value = ''
}

function handleApplyBasemap(settings: BasemapSettings): void {
  basemapSettings.value = { ...settings }
  basemapError.value = ''
  const label = BASEMAP_OPTIONS.find((option) => option.id === settings.id)?.label
  basemapStatus.value = `${label ?? '地图源'}配置已应用（不代表瓦片已全部加载）。`
  try {
    saveBasemapSettings(settings)
  } catch {
    basemapStatus.value = '地图配置已在本次会话应用，但浏览器不允许保存，下次需重新填写。'
  }
}

function handleBasemapError(message: string): void {
  basemapError.value = message
}

function handleViewerError(message: string): void {
  viewerReady.value = false
  viewerError.value = message
}

function resetSpatialState(): void {
  spatialReady.value = false
  stationLayer.value = null
  surfaceGridLayer.value = null
  builtInFaultLayer.value = null
  selectedStation.value = null
  normalFaultsVisible.value = true
  sinistralFaultsVisible.value = true
  dextralFaultsVisible.value = true
  userFaultsVisible.value = true
  userFaultLayer.value = null
  userFaultLoading.value = false
  userFaultError.value = ''
  conductorAnalysis.value = null
  conductorLabelsVisible.value = true
  highlightOutlineVisible.value = true
  userFaultMessage.value = currentModel.value
    ? '当前模型尚未导入用户断层。'
    : '请先加载 MT 模型，再选择完整的同名文件组。'
  resetVolumeState()
  cesiumView.value?.clearModelLayers()
}

function resetVolumeState(): void {
  volumeRequestSequence += 1
  volumeData.value = null
  volumeReady.value = false
  volumeLoading.value = false
  volumeProgress.value = null
  volumeResult.value = null
  volumeSettings.value = null
  colorScaleRange.value = null
  volumeError.value = ''
  volumeVisible.value = true
  opacityAdjustedModelId = null
}

function renderVolume(
  volume: ResistivityVolumeResponse,
  settings: VolumeRenderSettings,
): void {
  const requestId = ++volumeRequestSequence
  volumeSettings.value = settings
  volumeReady.value = false
  volumeLoading.value = true
  volumeProgress.value = null
  volumeResult.value = null
  volumeError.value = ''
  cesiumView.value?.setResistivityVolume({ requestId, volume, settings })
}

function updateVolumePresentation(settings: VolumeRenderSettings): void {
  try {
    const result = cesiumView.value?.updateResistivityPresentation(settings)
    if (!result) throw new Error('三维视图尚未准备好。')
    volumeSettings.value = settings
    volumeResult.value = result
    volumeReady.value = true
    volumeLoading.value = false
    volumeProgress.value = null
    volumeError.value = ''
    loadMessage.value = `地下显示已更新：第 ${result.firstVisibleLayerOneBased}～${result.maximumLayerOneBased} 层，共 ${result.renderedCellCount.toLocaleString('zh-CN')} 格。`
  } catch (error) {
    volumeLoading.value = false
    volumeError.value = error instanceof Error ? error.message : '地下显示更新失败。'
  }
}

function getModelColorScale(): { minimumOhmM: number; maximumOhmM: number } {
  if (!colorScaleRange.value) {
    colorScaleRange.value = {
      minimumOhmM: MATLAB_COLOR_MINIMUM_OHM_M,
      maximumOhmM: MATLAB_COLOR_MAXIMUM_OHM_M,
    }
  }
  return colorScaleRange.value
}

function createVolumeSettings(
  request: VolumeControlApplyRequest,
): VolumeRenderSettings {
  const colorScale = getModelColorScale()
  return {
    highlightedLayerOneBased: request.highlightedLayerOneBased,
    conductiveThresholdOhmM: request.conductiveThresholdOhmM,
    resistiveThresholdOhmM: request.resistiveThresholdOhmM,
    hiddenShallowLayerCount: request.hiddenShallowLayerCount,
    colorMinimumOhmM: colorScale.minimumOhmM,
    colorMaximumOhmM: colorScale.maximumOhmM,
  }
}

async function loadDefaultVolume(modelId: string): Promise<void> {
  const maximumLayer = Math.min(
    10,
    currentModel.value?.grid.display_limit.maximum_layer_one_based ?? 0,
  )
  if (maximumLayer < 1) {
    volumeLoading.value = false
    volumeError.value = '当前模型没有底部深度不超过 200 km 的完整层。'
    return
  }
  volumeLoading.value = true
  volumeError.value = ''
  try {
    const volume = await fetchResistivityVolume(maximumLayer)
    if (currentModel.value?.id !== modelId || volume.model_id !== modelId) return
    volumeData.value = volume
    const colorScale = getModelColorScale()
    renderVolume(volume, {
      highlightedLayerOneBased: 1,
      conductiveThresholdOhmM: null,
      resistiveThresholdOhmM: null,
      hiddenShallowLayerCount: 0,
      colorMinimumOhmM: colorScale.minimumOhmM,
      colorMaximumOhmM: colorScale.maximumOhmM,
    })
  } catch (error) {
    if (currentModel.value?.id !== modelId) return
    volumeLoading.value = false
    volumeReady.value = false
    volumeError.value = error instanceof Error ? error.message : '地下模型读取失败。'
  }
}

async function loadSpatialLayers(modelId: string): Promise<void> {
  spatialLoading.value = true
  let spatialLoaded = false
  try {
    const [stations, grid, builtInFaults, userFaultState, conductors] = await Promise.all([
      fetchStationLayer(),
      fetchSurfaceGridLayer(),
      fetchBuiltInFaults(),
      fetchCurrentUserFaults(),
      fetchConductorAnalysis(),
    ])
    if (
      currentModel.value?.id !== modelId ||
      stations.model_id !== modelId ||
      grid.model_id !== modelId ||
      builtInFaults.model_id !== modelId ||
      userFaultState.model_id !== modelId ||
      conductors.model_id !== modelId
    ) {
      return
    }
    stationLayer.value = stations
    surfaceGridLayer.value = grid
    builtInFaultLayer.value = builtInFaults
    userFaultLayer.value = userFaultState.layer
    conductorAnalysis.value = conductors
    userFaultMessage.value = userFaultState.layer
      ? `已恢复并绘制用户断层 ${userFaultState.layer.source_dataset_name}；核心区显示 ${userFaultDisplaySummary.value?.featureCount ?? 0} 条。`
      : '当前模型尚未导入用户断层。'
    cesiumView.value?.setModelLayers(stations, grid)
    cesiumView.value?.setFaultLayers(
      builtInFaults,
      userFaultState.layer,
      grid.bbox,
    )
    cesiumView.value?.setConductorAnalysis(conductors)
    spatialReady.value = true
    spatialLoaded = true
    loadMessage.value = `空间图层已绘制：${stations.feature_count} 个测站、${grid.line_count} 条核心区网格线、${builtInFaultDisplayCount.value} 条核心区内置断层${userFaultState.layer ? `和 ${userFaultDisplaySummary.value?.featureCount ?? 0} 条核心区用户断层` : ''}；识别 ${conductors.candidate_count} 个临时高导候选。`
  } catch (error) {
    if (currentModel.value?.id !== modelId) return
    spatialReady.value = false
    loadError.value = error instanceof Error ? error.message : '空间图层读取失败。'
    loadMessage.value = '模型仍保留在后端，但空间图层尚未绘制。'
  } finally {
    if (currentModel.value?.id === modelId) spatialLoading.value = false
  }
  if (spatialLoaded && currentModel.value?.id === modelId) {
    const defaultLayerCount = Math.min(
      10,
      currentModel.value.grid.display_limit.maximum_layer_one_based,
    )
    loadMessage.value = `地表空间图层已绘制，正在读取默认前 ${defaultLayerCount} 层地下模型。`
    await loadDefaultVolume(modelId)
  }
}

async function handleLoadUserFaults(files: UserFaultFiles): Promise<void> {
  const modelId = currentModel.value?.id
  if (!modelId) return
  userFaultLoading.value = true
  userFaultError.value = ''
  userFaultMessage.value = '正在校验文件组、读取属性并转换到 WGS84；旧用户断层暂时保留。'
  try {
    const state = await loadUserFaultFiles(files)
    if (currentModel.value?.id !== modelId || state.model_id !== modelId) return
    if (!state.layer) throw new Error('后端未返回已导入的用户断层。')
    userFaultLayer.value = state.layer
    userFaultsVisible.value = true
    cesiumView.value?.setUserFaultLayer(state.layer)
    userFaultMessage.value = `导入并绘制完成：源数据 ${state.layer.source_feature_count} 条，核心区显示 ${userFaultDisplaySummary.value?.featureCount ?? 0} 条、${userFaultDisplaySummary.value?.partCount ?? 0} 段。`
  } catch (error) {
    if (currentModel.value?.id !== modelId) return
    userFaultError.value = error instanceof Error ? error.message : '用户断层导入失败。'
    userFaultMessage.value = userFaultLayer.value
      ? '新文件未替换当前有效用户断层。'
      : '当前模型没有已导入的用户断层。'
  } finally {
    if (currentModel.value?.id === modelId) userFaultLoading.value = false
  }
}

async function handleClearUserFaults(): Promise<void> {
  const modelId = currentModel.value?.id
  if (!modelId) return
  userFaultLoading.value = true
  userFaultError.value = ''
  try {
    const result = await clearCurrentUserFaults()
    if (currentModel.value?.id !== modelId || result.model_id !== modelId) return
    userFaultLayer.value = null
    cesiumView.value?.setUserFaultLayer(null)
    userFaultMessage.value = result.had_user_faults
      ? '用户断层已从当前内存会话清除。'
      : '当前没有需要清除的用户断层。'
  } catch (error) {
    if (currentModel.value?.id !== modelId) return
    userFaultError.value = error instanceof Error ? error.message : '清除用户断层失败。'
  } finally {
    if (currentModel.value?.id === modelId) userFaultLoading.value = false
  }
}

async function handleApplyVolume(request: VolumeControlApplyRequest): Promise<void> {
  const modelId = currentModel.value?.id
  if (!modelId) return
  volumeVisible.value = true
  volumeLoading.value = true
  volumeError.value = ''
  await nextTick()
  try {
    let volume = volumeData.value
    if (
      volume &&
      volume.maximum_layer_one_based === request.maximumLayerOneBased &&
      volumeReady.value
    ) {
      const settings = createVolumeSettings(request)
      if (
        !volumeSettings.value ||
        volumeSettings.value.hiddenShallowLayerCount !== request.hiddenShallowLayerCount ||
        volumeSettings.value.conductiveThresholdOhmM !== request.conductiveThresholdOhmM ||
        volumeSettings.value.resistiveThresholdOhmM !== request.resistiveThresholdOhmM
      ) {
        loadMessage.value = '正在使用缓存数据重建阈值命中的立方体；色带范围保持不变。'
        renderVolume(volume, settings)
      } else {
        updateVolumePresentation(settings)
      }
      return
    }
    if (!volume || volume.maximum_layer_one_based !== request.maximumLayerOneBased) {
      volume = await fetchResistivityVolume(request.maximumLayerOneBased)
    }
    if (currentModel.value?.id !== modelId || volume.model_id !== modelId) return
    volumeData.value = volume
    renderVolume(volume, createVolumeSettings(request))
  } catch (error) {
    if (currentModel.value?.id !== modelId) return
    volumeLoading.value = false
    volumeReady.value = false
    volumeError.value = error instanceof Error ? error.message : '地下模型更新失败。'
  }
}

function handleHighlightVolume(layerOneBased: number): void {
  if (!volumeSettings.value || !volumeReady.value) return
  updateVolumePresentation({
    ...volumeSettings.value,
    highlightedLayerOneBased: layerOneBased,
  })
  if (!volumeError.value && volumeResult.value) {
    loadMessage.value = `高亮已切换到第 ${layerOneBased} 层：${volumeResult.value.highlightedTopDepthM.toFixed(1)}～${volumeResult.value.highlightedBottomDepthM.toFixed(1)} m。`
  }
}

async function handleApplyColorRange(
  minimumOhmM: number,
  maximumOhmM: number,
): Promise<void> {
  if (!volumeData.value || !volumeSettings.value) return
  volumeLoading.value = true
  await nextTick()
  updateVolumePresentation({
    ...volumeSettings.value,
    colorMinimumOhmM: minimumOhmM,
    colorMaximumOhmM: maximumOhmM,
  })
  if (!volumeError.value) {
    colorScaleRange.value = {
      minimumOhmM,
      maximumOhmM,
    }
  }
}

function handleVolumeProgress(progress: VolumeRenderProgress): void {
  if (progress.requestId !== volumeRequestSequence) return
  volumeProgress.value = progress
}

function handleVolumeRendered(result: VolumeRenderResult): void {
  if (
    result.requestId !== volumeRequestSequence ||
    result.modelId !== currentModel.value?.id
  ) {
    return
  }
  volumeResult.value = result
  volumeReady.value = true
  volumeLoading.value = false
  volumeProgress.value = null
  volumeError.value = ''
  if (opacityAdjustedModelId !== result.modelId) {
    earthOpacity.value = 0.35
    opacityAdjustedModelId = result.modelId
  }
  const thresholdParts: string[] = []
  if (result.conductiveThresholdOhmM !== null) {
    thresholdParts.push(`高导 ρ ≤ ${result.conductiveThresholdOhmM.toLocaleString('zh-CN')} Ω·m`)
  }
  if (result.resistiveThresholdOhmM !== null) {
    thresholdParts.push(`高阻 ρ ≥ ${result.resistiveThresholdOhmM.toLocaleString('zh-CN')} Ω·m`)
  }
  const thresholdMessage = thresholdParts.length
    ? `${thresholdParts.join('、')}，阈值外隐藏 ${result.thresholdHiddenCellCount.toLocaleString('zh-CN')} 格`
    : '默认综合异常判断，中间电阻率为30%背景、高阻为65%'
  loadMessage.value = `地下显示完成：第 ${result.firstVisibleLayerOneBased}～${result.maximumLayerOneBased} 层，创建 ${result.renderedCellCount.toLocaleString('zh-CN')} 格；浅表隐藏 ${result.shallowHiddenCellCount.toLocaleString('zh-CN')} 格；${thresholdMessage}。`
}

function handleVolumeRenderError(requestId: number, message: string): void {
  if (requestId !== volumeRequestSequence) return
  volumeLoading.value = false
  volumeReady.value = false
  volumeProgress.value = null
  volumeError.value = message
}

async function refreshCurrentModel(): Promise<void> {
  try {
    currentModel.value = await fetchCurrentModel()
    loadError.value = ''
    if (currentModel.value) {
      loadMessage.value = '已恢复后端内存中的当前模型，正在读取空间图层。'
      await loadSpatialLayers(currentModel.value.id)
    } else {
      resetSpatialState()
      loadMessage.value = '请选择同一模型的 .rho 与 .dat 文件。'
    }
  } catch (error) {
    loadError.value = error instanceof Error ? error.message : '检查后端状态失败。'
    loadMessage.value = ''
  }
}

async function handleLoad(rhoFile: File, datFile: File): Promise<void> {
  modelLoading.value = true
  loadError.value = ''
  loadMessage.value = '正在上传并解析；旧模型会保留到新模型校验成功。'
  try {
    currentModel.value = await loadModelFiles(rhoFile, datFile)
    resetSpatialState()
    loadMessage.value = currentModel.value.warnings.length
      ? `模型加载完成，返回 ${currentModel.value.warnings.length} 条警告；正在绘制空间图层。`
      : '模型加载完成，正在绘制空间图层。'
    await loadSpatialLayers(currentModel.value.id)
  } catch (error) {
    loadError.value = error instanceof Error ? error.message : '模型加载失败。'
    loadMessage.value = currentModel.value
      ? '新文件未替换当前模型。'
      : '当前没有已加载模型。'
  } finally {
    modelLoading.value = false
  }
}

async function handleClear(): Promise<void> {
  modelLoading.value = true
  loadError.value = ''
  try {
    await clearCurrentModel()
    currentModel.value = null
    resetSpatialState()
    loadMessage.value = '当前模型已清除，可以加载另一组文件。'
  } catch (error) {
    loadError.value = error instanceof Error ? error.message : '清除模型失败。'
  } finally {
    modelLoading.value = false
  }
}

onMounted(refreshCurrentModel)
</script>

<template>
  <div class="app-shell">
    <header class="app-header">
      <div class="brand-mark" aria-hidden="true">
        <span></span>
        <span></span>
        <span></span>
      </div>
      <div class="brand-copy">
        <h1>三维大地电磁可视化平台</h1>
        <p>3D Magnetotelluric Visualization Platform</p>
      </div>

      <div class="header-separator"></div>
      <div class="project-label">
        <span>当前工作区</span>
        <strong>{{ workspaceName }}</strong>
      </div>

      <div class="header-actions">
        <span class="milestone-chip">VISUALIZATION RC1</span>
        <button type="button" class="icon-button" aria-label="帮助" title="帮助">?</button>
      </div>
    </header>

    <main class="workspace">
      <LayerPanel
        :current-model="currentModel"
        :loading="modelLoading || spatialLoading"
        :spatial-ready="spatialReady"
        :stations-visible="stationsVisible"
        :station-labels-visible="stationLabelsVisible"
        :surface-grid-visible="surfaceGridVisible"
        :highlight-outline-visible="highlightOutlineVisible"
        :volume-visible="volumeVisible"
        :conductor-labels-visible="conductorLabelsVisible"
        :built-in-fault-layer="builtInFaultLayer"
        :built-in-fault-display-counts="builtInFaultDisplayCounts"
        :normal-faults-visible="normalFaultsVisible"
        :sinistral-faults-visible="sinistralFaultsVisible"
        :dextral-faults-visible="dextralFaultsVisible"
        :user-faults-visible="userFaultsVisible"
        :volume-loading="volumeLoading"
        :volume-ready="volumeReady"
        :volume-progress="volumeProgress"
        :volume-result="volumeResult"
        :conductor-candidate-count="conductorAnalysis?.candidate_count ?? 0"
        :volume-error="volumeError"
        :load-message="loadMessage"
        :load-error="loadError"
        :user-fault-layer="userFaultLayer"
        :user-fault-display-summary="userFaultDisplaySummary"
        :user-fault-loading="userFaultLoading"
        :user-fault-message="userFaultMessage"
        :user-fault-error="userFaultError"
        :basemap-settings="basemapSettings"
        :basemap-status="basemapStatus"
        :basemap-error="basemapError"
        @update:stations-visible="stationsVisible = $event"
        @update:station-labels-visible="stationLabelsVisible = $event"
        @update:surface-grid-visible="surfaceGridVisible = $event"
        @update:highlight-outline-visible="highlightOutlineVisible = $event"
        @update:volume-visible="volumeVisible = $event"
        @update:conductor-labels-visible="conductorLabelsVisible = $event"
        @update:normal-faults-visible="normalFaultsVisible = $event"
        @update:sinistral-faults-visible="sinistralFaultsVisible = $event"
        @update:dextral-faults-visible="dextralFaultsVisible = $event"
        @update:user-faults-visible="userFaultsVisible = $event"
        @apply-volume="handleApplyVolume"
        @highlight-volume="handleHighlightVolume"
        @load="handleLoad"
        @clear="handleClear"
        @load-user-faults="handleLoadUserFaults"
        @clear-user-faults="handleClearUserFaults"
        @apply-basemap="handleApplyBasemap"
      />

      <section class="map-stage" aria-label="三维地图工作区">
        <CesiumView
          ref="cesiumView"
          :opacity="earthOpacity"
          :stations-visible="stationsVisible"
          :station-labels-visible="stationLabelsVisible"
          :surface-grid-visible="surfaceGridVisible"
          :highlight-outline-visible="highlightOutlineVisible"
          :volume-visible="volumeVisible"
          :conductor-labels-visible="conductorLabelsVisible"
          :basemap-settings="basemapSettings"
          :normal-faults-visible="normalFaultsVisible"
          :sinistral-faults-visible="sinistralFaultsVisible"
          :dextral-faults-visible="dextralFaultsVisible"
          :user-faults-visible="userFaultsVisible"
          @ready="handleViewerReady"
          @error="handleViewerError"
          @basemap-error="handleBasemapError"
          @station-selected="selectedStation = $event"
          @volume-progress="handleVolumeProgress"
          @volume-rendered="handleVolumeRendered"
          @volume-render-error="handleVolumeRenderError"
        />
        <div class="map-vignette" aria-hidden="true"></div>

        <div v-if="!spatialReady" class="scene-empty-state" aria-live="polite">
          <div class="scene-ready-ring" aria-hidden="true"><span>3D</span></div>
          <h2>{{ currentModel ? '正在准备空间图层' : '三维场景已就绪' }}</h2>
          <p>
            {{ currentModel
              ? '正在转换并绘制测站与核心区地表网格'
              : '请从左侧加载经过 MATLAB 规则验证的 .rho + .dat' }}
          </p>
        </div>

        <MapToolbar
          :opacity="earthOpacity"
          @home="cesiumView?.flyHome()"
          @update:opacity="earthOpacity = $event"
        />

        <div class="view-label">
          <span class="view-label-dot"></span>
          {{ spatialReady ? '真实核心区 · WGS84' : '研究区方向 · 暂定全球视角' }}
        </div>

        <ColorLegend
          :ready="volumeReady"
          :loading="volumeLoading"
          :minimum-ohm-m="volumeResult?.colorMinimumOhmM ?? null"
          :maximum-ohm-m="volumeSettings?.colorMaximumOhmM ?? null"
          @apply-range="handleApplyColorRange"
        />

        <FaultLegend
          :visible="Boolean(builtInFaultLayer)"
          :user-available="Boolean(userFaultLayer)"
        />
      </section>

      <PropertyPanel
        :viewer-ready="viewerReady"
        :viewer-error="viewerError"
        :current-model="currentModel"
        :selected-station="selectedStation"
        :volume-loading="volumeLoading"
        :volume-error="volumeError"
        :volume-result="volumeResult"
        :conductor-analysis="conductorAnalysis"
      />
    </main>

    <StatusBar
      :viewer-ready="viewerReady"
      :model-loaded="Boolean(currentModel)"
      :loading="modelLoading || spatialLoading"
      :utm-epsg="currentModel?.georeference.utm_epsg ?? null"
      :spatial-ready="spatialReady"
      :station-count="stationLayer?.feature_count ?? 0"
      :grid-line-count="surfaceGridLayer?.line_count ?? 0"
      :volume-loading="volumeLoading"
      :volume-result="volumeResult"
    />
  </div>
</template>

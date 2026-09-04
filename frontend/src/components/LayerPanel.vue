<script setup lang="ts">
import type {
  BuiltInFaultCategory,
  BuiltInFaultLayerResponse,
  CurrentModelSummary,
  UserFaultFiles,
  UserFaultLayerResponse,
} from '../api/models'
import { FAULT_RENDER_STYLES } from '../gis/faultLayers'
import type {
  VolumeRenderProgress,
  VolumeRenderResult,
} from '../gis/resistivityVolume'
import {
  BASEMAP_OPTIONS,
  type BasemapSettings as BasemapSettingsValue,
} from '../gis/basemaps'
import BasemapSettings from './BasemapSettings.vue'
import DataLoader from './DataLoader.vue'
import UserFaultLoader from './UserFaultLoader.vue'
import VolumeControls from './VolumeControls.vue'
import type { VolumeControlApplyRequest } from './VolumeControls.vue'

const props = defineProps<{
  currentModel: CurrentModelSummary | null
  loading: boolean
  spatialReady: boolean
  stationsVisible: boolean
  stationLabelsVisible: boolean
  surfaceGridVisible: boolean
  highlightOutlineVisible: boolean
  volumeVisible: boolean
  conductorLabelsVisible: boolean
  builtInFaultLayer: BuiltInFaultLayerResponse | null
  builtInFaultDisplayCounts: Record<BuiltInFaultCategory, number> | null
  normalFaultsVisible: boolean
  sinistralFaultsVisible: boolean
  dextralFaultsVisible: boolean
  userFaultsVisible: boolean
  volumeLoading: boolean
  volumeReady: boolean
  volumeError: string
  volumeProgress: VolumeRenderProgress | null
  volumeResult: VolumeRenderResult | null
  conductorCandidateCount: number
  loadMessage: string
  loadError: string
  userFaultLayer: UserFaultLayerResponse | null
  userFaultDisplaySummary: { featureCount: number; partCount: number } | null
  userFaultLoading: boolean
  userFaultMessage: string
  userFaultError: string
  basemapSettings: BasemapSettingsValue
  basemapStatus: string
  basemapError: string
}>()

const emit = defineEmits<{
  'update:stationsVisible': [visible: boolean]
  'update:stationLabelsVisible': [visible: boolean]
  'update:surfaceGridVisible': [visible: boolean]
  'update:highlightOutlineVisible': [visible: boolean]
  'update:volumeVisible': [visible: boolean]
  'update:conductorLabelsVisible': [visible: boolean]
  'update:normalFaultsVisible': [visible: boolean]
  'update:sinistralFaultsVisible': [visible: boolean]
  'update:dextralFaultsVisible': [visible: boolean]
  'update:userFaultsVisible': [visible: boolean]
  applyVolume: [request: VolumeControlApplyRequest]
  highlightVolume: [layerOneBased: number]
  load: [rhoFile: File, datFile: File]
  clear: []
  loadUserFaults: [files: UserFaultFiles]
  clearUserFaults: []
  applyBasemap: [settings: BasemapSettingsValue]
}>()

function isChecked(event: Event): boolean {
  return (event.target as HTMLInputElement).checked
}

function forwardLoad(rhoFile: File, datFile: File): void {
  emit('load', rhoFile, datFile)
}

function builtInFaultCount(category: BuiltInFaultCategory): number {
  return props.builtInFaultDisplayCounts?.[category] ?? 0
}

function totalBuiltInFaultCount(): number {
  return props.builtInFaultDisplayCounts
    ? Object.values(props.builtInFaultDisplayCounts).reduce(
        (sum, count) => sum + count,
        0,
      )
    : 0
}

function currentBasemapLabel(): string {
  return (
    BASEMAP_OPTIONS.find((option) => option.id === props.basemapSettings.id)
      ?.label ?? '未知地图源'
  )
}
</script>

<template>
  <aside class="side-panel layer-panel" aria-label="图层与数据">
    <div class="panel-heading panel-title">
      <div>
        <p class="eyebrow">WORKSPACE</p>
        <h2>工作区</h2>
      </div>
      <span class="count-badge">
        {{ 1 + (spatialReady ? 2 : 0) + (volumeReady ? 1 : 0) + (builtInFaultLayer ? 3 : 0) + (userFaultLayer ? 1 : 0) }} / 8
      </span>
    </div>

    <details class="panel-group" open>
      <summary>
        <span><b>地图与图层</b><small>底图、测站、网格与断层</small></span>
      </summary>
      <div class="panel-group-body">
        <BasemapSettings
          :settings="basemapSettings"
          :status="basemapStatus"
          :error="basemapError"
          @apply="emit('applyBasemap', $event)"
        />

      <div class="layer-list">
        <div class="layer-item active">
          <span class="visibility-dot on"></span>
          <span class="layer-copy">
            <strong>基础地球</strong>
            <small>{{ currentBasemapLabel() }}</small>
          </span>
          <span class="layer-state">显示</span>
        </div>

        <div class="layer-item" :class="{ muted: !spatialReady }">
          <span class="visibility-dot" :class="{ on: spatialReady && stationsVisible }"></span>
          <span class="layer-copy">
            <strong>测站点位</strong>
            <small>{{ spatialReady ? `${currentModel?.data.station_count ?? 0} 个 WGS84 点` : '等待空间接口' }}</small>
          </span>
          <label class="switch-control" title="显示或隐藏测站">
            <input
              type="checkbox"
              :checked="stationsVisible"
              :disabled="!spatialReady"
              aria-label="显示测站"
              @change="emit('update:stationsVisible', isChecked($event))"
            />
            <span></span>
          </label>
          <label class="layer-subcontrol">
            <input
              type="checkbox"
              :checked="stationLabelsVisible"
              :disabled="!spatialReady || !stationsVisible"
              @change="emit('update:stationLabelsVisible', isChecked($event))"
            />
            显示测站名称
          </label>
        </div>

        <div class="layer-item" :class="{ muted: !spatialReady }">
          <span class="visibility-dot" :class="{ on: spatialReady && surfaceGridVisible }"></span>
          <span class="layer-copy">
            <strong>地表核心网格</strong>
            <small>
              {{ spatialReady
                ? `${currentModel?.core.northing.cell_count ?? 0} × ${currentModel?.core.easting.cell_count ?? 0} 核心区`
                : '等待空间接口' }}
            </small>
          </span>
          <label class="switch-control" title="显示或隐藏地表核心网格">
            <input
              type="checkbox"
              :checked="surfaceGridVisible"
              :disabled="!spatialReady"
              aria-label="显示地表核心网格"
              @change="emit('update:surfaceGridVisible', isChecked($event))"
            />
            <span></span>
          </label>
          <label class="layer-subcontrol">
            <input
              type="checkbox"
              :checked="highlightOutlineVisible"
              :disabled="!volumeReady || !volumeVisible"
              @change="emit('update:highlightOutlineVisible', isChecked($event))"
            />
            显示高亮层边框
          </label>
        </div>

        <div class="layer-subsection-heading">
          <span>地表断层</span>
          <small>{{ builtInFaultLayer ? `${totalBuiltInFaultCount()} 条核心区内置断层` : '等待模型范围' }}</small>
        </div>

        <div class="layer-item" :class="{ muted: !builtInFaultLayer }">
          <span
            class="fault-style-swatch"
            :style="{ backgroundColor: FAULT_RENDER_STYLES.normal.colorCss }"
          ></span>
          <span class="layer-copy">
            <strong>正断层</strong>
            <small>{{ builtInFaultLayer ? `${builtInFaultCount('normal')} 条 · 2 px` : '等待模型' }}</small>
          </span>
          <label class="switch-control" title="显示或隐藏正断层">
            <input
              type="checkbox"
              :checked="normalFaultsVisible"
              :disabled="!builtInFaultLayer"
              aria-label="显示正断层"
              @change="emit('update:normalFaultsVisible', isChecked($event))"
            />
            <span></span>
          </label>
        </div>

        <div class="layer-item" :class="{ muted: !builtInFaultLayer }">
          <span
            class="fault-style-swatch"
            :style="{ backgroundColor: FAULT_RENDER_STYLES.sinistral.colorCss }"
          ></span>
          <span class="layer-copy">
            <strong>左旋走滑断层</strong>
            <small>{{ builtInFaultLayer ? `${builtInFaultCount('sinistral')} 条 · 2 px` : '等待模型' }}</small>
          </span>
          <label class="switch-control" title="显示或隐藏左旋走滑断层">
            <input
              type="checkbox"
              :checked="sinistralFaultsVisible"
              :disabled="!builtInFaultLayer"
              aria-label="显示左旋走滑断层"
              @change="emit('update:sinistralFaultsVisible', isChecked($event))"
            />
            <span></span>
          </label>
        </div>

        <div class="layer-item" :class="{ muted: !builtInFaultLayer }">
          <span
            class="fault-style-swatch"
            :style="{ backgroundColor: FAULT_RENDER_STYLES.dextral.colorCss }"
          ></span>
          <span class="layer-copy">
            <strong>右旋走滑断层</strong>
            <small>{{ builtInFaultLayer ? `${builtInFaultCount('dextral')} 条 · 2 px` : '等待模型' }}</small>
          </span>
          <label class="switch-control" title="显示或隐藏右旋走滑断层">
            <input
              type="checkbox"
              :checked="dextralFaultsVisible"
              :disabled="!builtInFaultLayer"
              aria-label="显示右旋走滑断层"
              @change="emit('update:dextralFaultsVisible', isChecked($event))"
            />
            <span></span>
          </label>
        </div>

        <div class="layer-item" :class="{ muted: !userFaultLayer }">
          <span
            class="fault-style-swatch"
            :style="{ backgroundColor: FAULT_RENDER_STYLES.user.colorCss }"
          ></span>
          <span class="layer-copy">
            <strong>用户断层</strong>
            <small>
              {{ userFaultLayer
                ? `${userFaultDisplaySummary?.featureCount ?? 0} 条 · ${userFaultDisplaySummary?.partCount ?? 0} 段 · 3 px`
                : currentModel ? '等待用户导入' : '等待模型' }}
            </small>
          </span>
          <label class="switch-control" title="显示或隐藏用户断层">
            <input
              type="checkbox"
              :checked="userFaultsVisible"
              :disabled="!userFaultLayer"
              aria-label="显示用户断层"
              @change="emit('update:userFaultsVisible', isChecked($event))"
            />
            <span></span>
          </label>
        </div>

        <div class="layer-item" :class="{ muted: !currentModel }">
          <span class="visibility-dot" :class="{ on: currentModel && volumeVisible }"></span>
          <span class="layer-copy">
            <strong>地下电阻率模型</strong>
            <small>
              {{ volumeLoading
                ? '正在分批绘制'
                : volumeResult
                  ? `${volumeResult.visibleLayerCount} 个可见层 · ${volumeResult.renderedCellCount.toLocaleString('zh-CN')} 格 · C候选 ${conductorCandidateCount}`
                  : currentModel ? '等待体数据接口' : '等待后端解析' }}
            </small>
          </span>
          <label class="switch-control" title="显示或隐藏地下电阻率模型">
            <input
              type="checkbox"
              :checked="volumeVisible"
              :disabled="!currentModel"
              aria-label="显示地下电阻率模型"
              @change="emit('update:volumeVisible', isChecked($event))"
            />
            <span></span>
          </label>
          <label class="layer-subcontrol">
            <input
              type="checkbox"
              :checked="conductorLabelsVisible"
              :disabled="!currentModel || conductorCandidateCount === 0 || !volumeVisible"
              @change="emit('update:conductorLabelsVisible', isChecked($event))"
            />
            显示高导候选编号
          </label>
        </div>
      </div>
      </div>
    </details>

    <details class="panel-group" open>
      <summary>
        <span><b>地下模型</b><small>层位、阈值与显示范围</small></span>
      </summary>
      <div class="panel-group-body compact">
        <VolumeControls
          :current-model="currentModel"
          :loading="volumeLoading"
          :ready="volumeReady"
          :error="volumeError"
          :progress="volumeProgress"
          :result="volumeResult"
          @apply="emit('applyVolume', $event)"
          @highlight="emit('highlightVolume', $event)"
        />
      </div>
    </details>

    <details class="panel-group">
      <summary>
        <span><b>数据导入</b><small>MT 模型与用户断层</small></span>
      </summary>
      <div class="panel-group-body compact">
        <DataLoader
          :current-model="currentModel"
          :loading="loading"
          :message="loadMessage"
          :error="loadError"
          @load="forwardLoad"
          @clear="emit('clear')"
        />

        <UserFaultLoader
          :current-model="currentModel"
          :layer="userFaultLayer"
          :loading="userFaultLoading"
          :message="userFaultMessage"
          :error="userFaultError"
          @load="emit('loadUserFaults', $event)"
          @clear="emit('clearUserFaults')"
        />
      </div>
    </details>

    <details class="panel-group panel-group-secondary">
      <summary>
        <span><b>开发与数据说明</b><small>阶段状态和显示约定</small></span>
      </summary>
      <div class="panel-group-body compact">
        <section class="workflow-card">
          <p class="eyebrow">DATA PIPELINE</p>
          <h3>当前接入进度</h3>
          <ol>
            <li><span>01</span> 前端运行骨架</li>
            <li><span>02</span> MATLAB 规则核对</li>
            <li><span>03</span> 后端标准化接口</li>
            <li><span>04</span> 地表空间图层</li>
            <li><span>05</span> 前 10 层地下模型</li>
            <li><span>06</span> 用户断层文件输入</li>
            <li><span>07</span> Cesium 断层显示</li>
            <li class="current"><span>08</span> 双阈值与高导候选</li>
          </ol>
        </section>

        <div class="panel-note">
          <span class="note-icon">i</span>
          <p>断层只显示在地表核心区内部；线抬升约50 m，进入约300 km后显示去重名称。</p>
        </div>
      </div>
    </details>
  </aside>
</template>

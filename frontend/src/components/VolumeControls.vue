<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'

import type { CurrentModelSummary } from '../api/models'
import type {
  VolumeRenderProgress,
  VolumeRenderResult,
} from '../gis/resistivityVolume'
export interface VolumeControlApplyRequest {
  maximumLayerOneBased: number
  highlightedLayerOneBased: number
  conductiveThresholdOhmM: number | null
  resistiveThresholdOhmM: number | null
  hiddenShallowLayerCount: number
}

const props = defineProps<{
  currentModel: CurrentModelSummary | null
  loading: boolean
  ready: boolean
  error: string
  progress: VolumeRenderProgress | null
  result: VolumeRenderResult | null
}>()

const emit = defineEmits<{
  apply: [request: VolumeControlApplyRequest]
  highlight: [layerOneBased: number]
}>()

const maximumLayer = ref(10)
const hiddenShallowLayerCount = ref(0)
const highlightedLayer = ref(1)
const conductiveThresholdText = ref('')
const resistiveThresholdText = ref('')
const validationMessage = ref('')

const maximumEligibleLayer = computed(
  () => props.currentModel?.grid.display_limit.maximum_layer_one_based ?? 0,
)
const currentDisplayedMaximumLayer = computed(
  () => props.result?.maximumLayerOneBased ?? 0,
)
const progressText = computed(() => {
  if (!props.progress) return props.ready ? '地下模型已绘制' : '等待模型数据'
  if (props.progress.stage === 'preparing') {
    return `准备数据 ${formatInteger(props.progress.preparedCellCount)} / ${formatInteger(props.progress.candidateCellCount)}`
  }
  if (props.progress.stage === 'building') {
    return `创建批次 ${props.progress.completedBatchCount} / ${props.progress.totalBatchCount} · ${formatInteger(props.progress.renderedCellCount)} 格`
  }
  return `GPU 编译 ${props.progress.completedBatchCount} 个批次…`
})

watch(
  () => props.currentModel?.id,
  () => {
    maximumLayer.value = Math.min(10, maximumEligibleLayer.value)
    hiddenShallowLayerCount.value = 0
    highlightedLayer.value = 1
    conductiveThresholdText.value = ''
    resistiveThresholdText.value = ''
    validationMessage.value = ''
  },
  { immediate: true },
)

watch(
  () => props.result?.highlightedLayerOneBased,
  (layer) => {
    if (layer) highlightedLayer.value = layer
  },
)

function apply(): void {
  validationMessage.value = ''
  if (
    !Number.isInteger(maximumLayer.value) ||
    maximumLayer.value < 1 ||
    maximumLayer.value > maximumEligibleLayer.value
  ) {
    validationMessage.value = `显示层数必须是 1～${maximumEligibleLayer.value} 的整数；更深完整层已超过 200 km。`
    return
  }
  if (
    !Number.isInteger(hiddenShallowLayerCount.value) ||
    hiddenShallowLayerCount.value < 0 ||
    hiddenShallowLayerCount.value >= maximumLayer.value
  ) {
    validationMessage.value = `隐藏浅表层数必须是 0～${Math.max(0, maximumLayer.value - 1)} 的整数，并至少保留一层。`
    return
  }
  const firstVisibleLayer = hiddenShallowLayerCount.value + 1
  if (highlightedLayer.value < firstVisibleLayer) {
    highlightedLayer.value = firstVisibleLayer
  }
  if (
    !Number.isInteger(highlightedLayer.value) ||
    highlightedLayer.value < firstVisibleLayer ||
    highlightedLayer.value > maximumLayer.value
  ) {
    validationMessage.value = `高亮层必须是 ${firstVisibleLayer}～${maximumLayer.value} 的整数。`
    return
  }

  const conductiveInput = conductiveThresholdText.value.trim()
  const resistiveInput = resistiveThresholdText.value.trim()
  const conductiveThreshold =
    conductiveInput === '' ? null : Number(conductiveInput)
  const resistiveThreshold = resistiveInput === '' ? null : Number(resistiveInput)
  if (
    conductiveThreshold !== null &&
    (!Number.isFinite(conductiveThreshold) || !(conductiveThreshold > 0))
  ) {
    validationMessage.value = '高导上限必须大于 0，留空表示不单独筛选高导。'
    return
  }
  if (
    resistiveThreshold !== null &&
    (!Number.isFinite(resistiveThreshold) || !(resistiveThreshold > 0))
  ) {
    validationMessage.value = '高阻下限必须大于 0，留空表示不单独筛选高阻。'
    return
  }
  if (
    conductiveThreshold !== null &&
    resistiveThreshold !== null &&
    conductiveThreshold >= resistiveThreshold
  ) {
    validationMessage.value = '高导上限必须小于高阻下限。'
    return
  }
  emit('apply', {
    maximumLayerOneBased: maximumLayer.value,
    highlightedLayerOneBased: highlightedLayer.value,
    conductiveThresholdOhmM: conductiveThreshold,
    resistiveThresholdOhmM: resistiveThreshold,
    hiddenShallowLayerCount: hiddenShallowLayerCount.value,
  })
}

function updateConductiveThresholdText(event: Event): void {
  conductiveThresholdText.value = (event.target as HTMLInputElement).value
}

function updateResistiveThresholdText(event: Event): void {
  resistiveThresholdText.value = (event.target as HTMLInputElement).value
}

function shiftHighlight(direction: -1 | 1): void {
  if (props.loading || !props.ready || !props.result) return
  const next = Math.min(
    currentDisplayedMaximumLayer.value,
    Math.max(
      props.result.firstVisibleLayerOneBased,
      props.result.highlightedLayerOneBased + direction,
    ),
  )
  if (next === props.result.highlightedLayerOneBased) return
  highlightedLayer.value = next
  validationMessage.value = ''
  emit('highlight', next)
}

function applyHighlightedInput(): void {
  if (
    props.loading ||
    !props.ready ||
    !Number.isInteger(highlightedLayer.value) ||
    highlightedLayer.value < (props.result?.firstVisibleLayerOneBased ?? 1) ||
    highlightedLayer.value > currentDisplayedMaximumLayer.value
  ) {
    return
  }
  if (highlightedLayer.value !== props.result?.highlightedLayerOneBased) {
    emit('highlight', highlightedLayer.value)
  }
}

function handleKeydown(event: KeyboardEvent): void {
  if (event.key !== 'ArrowUp' && event.key !== 'ArrowDown') return
  const target = event.target
  if (
    target instanceof HTMLInputElement ||
    target instanceof HTMLTextAreaElement ||
    target instanceof HTMLSelectElement ||
    (target instanceof HTMLElement && target.isContentEditable)
  ) {
    return
  }
  event.preventDefault()
  shiftHighlight(event.key === 'ArrowUp' ? -1 : 1)
}

onMounted(() => window.addEventListener('keydown', handleKeydown))
onBeforeUnmount(() => window.removeEventListener('keydown', handleKeydown))

function formatInteger(value: number): string {
  return value.toLocaleString('zh-CN')
}
</script>

<template>
  <section class="volume-controls" aria-label="地下模型显示控制">
    <div class="volume-controls-heading">
      <div>
        <p class="eyebrow">UNDERGROUND MODEL</p>
        <h3>地下电阻率</h3>
      </div>
      <span :class="{ active: ready }">{{ loading ? '处理中' : ready ? '已绘制' : '待绘制' }}</span>
    </div>

    <div class="volume-input-grid">
      <label>
        <span>显示到第几层</span>
        <input
          v-model.number="maximumLayer"
          type="number"
          min="1"
          :max="maximumEligibleLayer"
          step="1"
          :disabled="!currentModel || loading"
        />
      </label>
      <label>
        <span>隐藏浅表前几层</span>
        <input
          v-model.number="hiddenShallowLayerCount"
          type="number"
          min="0"
          :max="Math.max(0, maximumLayer - 1)"
          step="1"
          :disabled="!currentModel || loading"
        />
      </label>
      <label>
        <span>高亮第几层</span>
        <input
          v-model.number="highlightedLayer"
          type="number"
          :min="hiddenShallowLayerCount + 1"
          :max="maximumLayer"
          step="1"
          :disabled="!currentModel || loading"
          @change="applyHighlightedInput"
        />
      </label>
      <label>
        <span>高导上限（Ω·m）</span>
        <input
          :value="conductiveThresholdText"
          type="number"
          min="0"
          step="any"
          placeholder="例如 30"
          :disabled="!currentModel || loading"
          @input="updateConductiveThresholdText"
        />
        <small>命中部分的外围由 70% 向内部满亮渐变。</small>
      </label>
      <label>
        <span>高阻下限（Ω·m）</span>
        <input
          :value="resistiveThresholdText"
          type="number"
          min="0"
          step="any"
          placeholder="例如 1000"
          :disabled="!currentModel || loading"
          @input="updateResistiveThresholdText"
        />
        <small>填写阈值后，命中部分保持满亮。</small>
      </label>
      <p class="wide volume-limit-note">
        两项均留空：保留全部体素，高导最亮、中间值30%、高阻65%。填写任一阈值后，只显示命中范围，其他立方体完全隐藏。
      </p>
    </div>

    <div class="highlight-stepper" aria-label="高亮层快速切换">
      <button
        type="button"
        class="secondary-button"
        :disabled="loading || !ready || (result?.highlightedLayerOneBased ?? 1) <= (result?.firstVisibleLayerOneBased ?? 1)"
        @click="shiftHighlight(-1)"
      >
        ↑ 上一层（浅）
      </button>
      <strong>第 {{ result?.highlightedLayerOneBased ?? highlightedLayer }} 层</strong>
      <button
        type="button"
        class="secondary-button"
        :disabled="loading || !ready || (result?.highlightedLayerOneBased ?? 0) >= currentDisplayedMaximumLayer"
        @click="shiftHighlight(1)"
      >
        ↓ 下一层（深）
      </button>
    </div>

    <p v-if="currentModel" class="volume-limit-note">
      严格显示边界：200 km；当前文件最多第 {{ maximumEligibleLayer }} 层，底部
      {{ (currentModel.grid.display_limit.bottom_depth_m / 1000).toFixed(1) }} km。
    </p>
    <p v-if="result" class="volume-limit-note">
      当前可见层：第 {{ result.firstVisibleLayerOneBased }}～{{ result.maximumLayerOneBased }} 层；
      已隐藏浅表 {{ result.hiddenShallowLayerCount }} 层。
    </p>

    <button
      type="button"
      class="primary-button volume-apply-button"
      :disabled="!currentModel || loading"
      @click="apply"
    >
      {{ loading ? '正在更新…' : ready ? '更新地下模型' : '显示地下模型' }}
    </button>

    <p v-if="validationMessage" class="volume-validation">{{ validationMessage }}</p>
    <p v-else-if="error" class="volume-validation">{{ error }}</p>
    <p class="volume-progress" aria-live="polite">{{ progressText }}</p>
    <p v-if="result" class="volume-result-note">
      第 {{ result.highlightedLayerOneBased }} 层：{{ result.highlightedTopDepthM.toFixed(1) }}～{{ result.highlightedBottomDepthM.toFixed(1) }} m
    </p>
    <p v-if="ready" class="volume-keyboard-note">地图操作时可用键盘 ↑ / ↓ 即时切换高亮层。</p>
  </section>
</template>

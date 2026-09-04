<script setup lang="ts">
import { ref, watch } from 'vue'

import { matlabReversedJetCssGradient } from '../gis/matlabColormap'

const props = defineProps<{
  ready: boolean
  loading: boolean
  minimumOhmM: number | null
  maximumOhmM: number | null
}>()

const emit = defineEmits<{
  applyRange: [minimumOhmM: number, maximumOhmM: number]
}>()

const editing = ref(false)
const minimumText = ref('')
const maximumText = ref('')
const validationMessage = ref('')
const legendScaleBackground = matlabReversedJetCssGradient()

watch(
  () => [props.minimumOhmM, props.maximumOhmM] as const,
  ([minimum, maximum]) => {
    minimumText.value = minimum === null ? '' : String(minimum)
    maximumText.value = maximum === null ? '' : String(maximum)
  },
  { immediate: true },
)

function openEditor(): void {
  if (!props.ready || props.loading) return
  editing.value = true
  validationMessage.value = ''
}

function applyRange(): void {
  const minimum = Number(minimumText.value)
  const value = Number(maximumText.value)
  if (!(minimum > 0)) {
    validationMessage.value = '色带最小值必须大于 0。'
    return
  }
  if (!(value > 0)) {
    validationMessage.value = '色带最大值必须大于 0。'
    return
  }
  if (!(value > minimum)) {
    validationMessage.value = `色带最大值必须大于最小值 ${formatValue(minimum)} Ω·m。`
    return
  }
  validationMessage.value = ''
  editing.value = false
  emit('applyRange', minimum, value)
}

function formatValue(value: number | null): string {
  if (value === null) return '—'
  if (value >= 10_000 || value < 0.1) return value.toExponential(2)
  return value.toLocaleString('zh-CN', { maximumFractionDigits: 2 })
}
</script>

<template>
  <aside class="color-legend" aria-label="电阻率颜色图例">
    <div class="legend-heading">
      <div>
        <p class="eyebrow">RESISTIVITY</p>
        <strong>电阻率图例</strong>
      </div>
      <span>{{ loading ? '更新中' : ready ? 'MATLAB log10' : '待数据' }}</span>
    </div>
    <button
      type="button"
      class="legend-scale"
      :style="{ background: legendScaleBackground }"
      :disabled="!ready || loading"
      title="点击设置 MATLAB 色带范围"
      aria-label="设置色带最小和最大电阻率"
      @click="openEditor"
    ></button>
    <div class="legend-labels">
      <span>{{ formatValue(minimumOhmM) }}</span>
      <span>Ω·m</span>
      <span>{{ formatValue(maximumOhmM) }}</span>
    </div>
    <div v-if="editing" class="legend-editor">
      <label>
        <span>色带最小值（Ω·m）</span>
        <input v-model="minimumText" type="number" min="0" step="any" @keydown.enter="applyRange" />
      </label>
      <label>
        <span>色带最大值（Ω·m）</span>
        <input v-model="maximumText" type="number" min="0" step="any" @keydown.enter="applyRange" />
      </label>
      <div>
        <button type="button" class="primary-button" @click="applyRange">应用颜色</button>
        <button type="button" class="secondary-button" @click="editing = false">取消</button>
      </div>
      <p v-if="validationMessage">{{ validationMessage }}</p>
    </div>
    <p>与 MATLAB 一致：实际 Ω·m 按 log10 映射到反转 jet(64)，低阻为红色、高阻为蓝色；筛选不会重设颜色。</p>
  </aside>
</template>

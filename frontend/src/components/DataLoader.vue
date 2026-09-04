<script setup lang="ts">
import { computed, ref, watch } from 'vue'

import type { CurrentModelSummary } from '../api/models'

const props = defineProps<{
  currentModel: CurrentModelSummary | null
  loading: boolean
  message: string
  error: string
}>()

const emit = defineEmits<{
  load: [rhoFile: File, datFile: File]
  clear: []
}>()

const rhoFile = ref<File | null>(null)
const datFile = ref<File | null>(null)
const rhoInput = ref<HTMLInputElement | null>(null)
const datInput = ref<HTMLInputElement | null>(null)
const selectionError = ref('')

const canLoad = computed(
  () => Boolean(rhoFile.value && datFile.value) && !props.loading,
)

function setFile(event: Event, kind: 'rho' | 'dat'): void {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0] ?? null
  if (kind === 'rho') rhoFile.value = file
  else datFile.value = file
  selectionError.value = ''
}

function submit(): void {
  if (!rhoFile.value || !datFile.value) {
    selectionError.value = '请同时选择 .rho 和 .dat 文件。'
    return
  }
  emit('load', rhoFile.value, datFile.value)
}

function resetSelection(): void {
  rhoFile.value = null
  datFile.value = null
  if (rhoInput.value) rhoInput.value.value = ''
  if (datInput.value) datInput.value.value = ''
}

function clearModel(): void {
  emit('clear')
  resetSelection()
}

function formatBytes(size: number): string {
  if (size < 1024) return `${size} B`
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`
  return `${(size / 1024 / 1024).toFixed(2)} MB`
}

watch(
  () => props.currentModel?.id,
  (nextId, previousId) => {
    if (nextId && nextId !== previousId) resetSelection()
  },
)
</script>

<template>
  <section class="data-loader" aria-label="加载模型数据">
    <div class="data-loader-heading">
      <div>
        <p class="eyebrow">LOCAL DATA</p>
        <h3>加载反演模型</h3>
      </div>
      <span class="session-state" :class="{ active: currentModel }">
        {{ currentModel ? '已加载' : '空会话' }}
      </span>
    </div>

    <label class="file-field">
      <span>.rho 模型</span>
      <input
        ref="rhoInput"
        type="file"
        accept=".rho"
        :disabled="loading"
        @change="setFile($event, 'rho')"
      />
      <small>{{ rhoFile ? `${rhoFile.name} · ${formatBytes(rhoFile.size)}` : '选择文件' }}</small>
    </label>

    <label class="file-field">
      <span>.dat 测站</span>
      <input
        ref="datInput"
        type="file"
        accept=".dat"
        :disabled="loading"
        @change="setFile($event, 'dat')"
      />
      <small>{{ datFile ? `${datFile.name} · ${formatBytes(datFile.size)}` : '选择文件' }}</small>
    </label>

    <div class="loader-actions">
      <button class="primary-button" type="button" :disabled="!canLoad" @click="submit">
        {{ loading ? '上传并解析中…' : '加载模型' }}
      </button>
      <button
        class="secondary-button"
        type="button"
        :disabled="loading || !currentModel"
        @click="clearModel"
      >
        清除
      </button>
    </div>

    <p v-if="selectionError || error" class="loader-message error">
      {{ selectionError || error }}
    </p>
    <p v-else class="loader-message" :class="{ working: loading }">{{ message }}</p>
  </section>
</template>

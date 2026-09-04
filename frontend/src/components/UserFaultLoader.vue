<script setup lang="ts">
import { computed, ref, watch } from 'vue'

import type {
  CurrentModelSummary,
  UserFaultFiles,
  UserFaultLayerResponse,
} from '../api/models'

const props = defineProps<{
  currentModel: CurrentModelSummary | null
  layer: UserFaultLayerResponse | null
  loading: boolean
  message: string
  error: string
}>()

const emit = defineEmits<{
  load: [files: UserFaultFiles]
  clear: []
}>()

const input = ref<HTMLInputElement | null>(null)
const selectedFiles = ref<UserFaultFiles | null>(null)
const selectionError = ref('')

const canLoad = computed(
  () => Boolean(props.currentModel && selectedFiles.value) && !props.loading,
)

const selectedNames = computed(() => {
  const files = selectedFiles.value
  if (!files) return []
  return [files.shp, files.shx, files.dbf, files.prj, files.cpg]
    .filter((file): file is File => file !== null)
    .map((file) => file.name)
})

function chooseFiles(event: Event): void {
  const target = event.target as HTMLInputElement
  const chosen = Array.from(target.files ?? [])
  selectionError.value = ''
  selectedFiles.value = null
  if (!chosen.length) return

  const allowed = new Set(['.shp', '.shx', '.dbf', '.prj', '.cpg'])
  const byExtension = new Map<string, File>()
  const stems = new Set<string>()
  for (const file of chosen) {
    const dotIndex = file.name.lastIndexOf('.')
    const extension = dotIndex >= 0 ? file.name.slice(dotIndex).toLowerCase() : ''
    const stem = dotIndex >= 0 ? file.name.slice(0, dotIndex) : file.name
    if (!allowed.has(extension)) {
      selectionError.value = `不支持文件 ${file.name}；请选择 .shp/.shx/.dbf/.prj 和可选 .cpg。`
      return
    }
    if (byExtension.has(extension)) {
      selectionError.value = `重复选择了 ${extension} 文件。`
      return
    }
    byExtension.set(extension, file)
    stems.add(stem.toLocaleLowerCase())
  }

  const required = ['.shp', '.shx', '.dbf', '.prj']
  const missing = required.filter((extension) => !byExtension.has(extension))
  if (missing.length) {
    selectionError.value = `缺少必需文件：${missing.join('、')}。`
    return
  }
  if (stems.size !== 1) {
    selectionError.value = '所选文件必须同名，例如 GCF.shp、GCF.shx、GCF.dbf、GCF.prj。'
    return
  }

  selectedFiles.value = {
    shp: byExtension.get('.shp')!,
    shx: byExtension.get('.shx')!,
    dbf: byExtension.get('.dbf')!,
    prj: byExtension.get('.prj')!,
    cpg: byExtension.get('.cpg') ?? null,
  }
}

function submit(): void {
  if (!props.currentModel) {
    selectionError.value = '请先加载 .rho + .dat 模型。'
    return
  }
  if (!selectedFiles.value) {
    selectionError.value = '请一次选择完整的同名 Shapefile 文件组。'
    return
  }
  emit('load', selectedFiles.value)
}

function resetSelection(): void {
  selectedFiles.value = null
  selectionError.value = ''
  if (input.value) input.value.value = ''
}

watch(
  () => props.currentModel?.id,
  () => resetSelection(),
)
</script>

<template>
  <section class="data-loader user-fault-loader" aria-label="导入用户断层">
    <div class="data-loader-heading">
      <div>
        <p class="eyebrow">FAULT DATA · M3B-3</p>
        <h3>用户断层 Shapefile</h3>
      </div>
      <span class="session-state" :class="{ active: layer }">
        {{ layer ? '已导入' : currentModel ? '可导入' : '等待模型' }}
      </span>
    </div>

    <label class="file-field">
      <span>完整同名文件组</span>
      <input
        ref="input"
        type="file"
        multiple
        accept=".shp,.shx,.dbf,.prj,.cpg"
        :disabled="loading || !currentModel"
        @change="chooseFiles"
      />
      <small v-if="selectedNames.length">{{ selectedNames.join(' · ') }}</small>
      <small v-else>.shp/.shx/.dbf/.prj 必需，.cpg 可选</small>
    </label>

    <div class="loader-actions">
      <button class="primary-button" type="button" :disabled="!canLoad" @click="submit">
        {{ loading ? '校验并转换中…' : layer ? '替换用户断层' : '导入用户断层' }}
      </button>
      <button
        class="secondary-button"
        type="button"
        :disabled="loading || !layer"
        @click="emit('clear')"
      >
        清除
      </button>
    </div>

    <dl v-if="layer" class="fault-import-summary">
      <div><dt>数据</dt><dd>{{ layer.source_dataset_name }}</dd></div>
      <div>
        <dt>坐标</dt>
        <dd>{{ layer.source_crs_authority ?? layer.source_crs_name }} → WGS84</dd>
      </div>
      <div><dt>编码</dt><dd>{{ layer.text_encoding }}</dd></div>
      <div>
        <dt>范围</dt>
        <dd>{{ layer.feature_count }} / {{ layer.source_feature_count }} 条完整断层</dd>
      </div>
      <div><dt>线段</dt><dd>{{ layer.part_count }} 段 · {{ layer.point_count }} 点</dd></div>
      <div><dt>名称</dt><dd>{{ layer.name_field ?? '回退为文件名' }}</dd></div>
    </dl>

    <p v-if="selectionError || error" class="loader-message error">
      {{ selectionError || error }}
    </p>
    <p v-else class="loader-message" :class="{ working: loading }">
      {{ message || '导入成功后会立即在 Cesium 中显示亮绿色用户断层。' }}
    </p>
  </section>
</template>

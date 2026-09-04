<script setup lang="ts">
import { computed, ref, watch } from 'vue'

import {
  BASEMAP_OPTIONS,
  type BasemapSettings,
  validateBasemapSettings,
} from '../gis/basemaps'

const props = defineProps<{
  settings: BasemapSettings
  status: string
  error: string
}>()

const emit = defineEmits<{
  apply: [settings: BasemapSettings]
}>()

const draft = ref<BasemapSettings>({ ...props.settings })
const validationMessage = ref('')

const selectedOption = computed(
  () => BASEMAP_OPTIONS.find((option) => option.id === draft.value.id)!,
)

watch(
  () => props.settings,
  (settings) => {
    draft.value = { ...settings }
  },
  { deep: true },
)

function apply(): void {
  validationMessage.value = validateBasemapSettings(draft.value)
  if (validationMessage.value) return
  emit('apply', { ...draft.value })
}
</script>

<template>
  <div class="basemap-settings" aria-label="地图源设置">
    <label class="settings-field">
      <span>基础地图</span>
      <select v-model="draft.id">
        <option v-for="option in BASEMAP_OPTIONS" :key="option.id" :value="option.id">
          {{ option.label }}
        </option>
      </select>
    </label>

    <p class="settings-hint">{{ selectedOption.description }}</p>

    <label v-if="selectedOption.credential === 'tianditu'" class="settings-field">
      <span>天地图 Key</span>
      <input v-model.trim="draft.tiandituKey" type="password" autocomplete="off" placeholder="输入 Key" />
    </label>

    <label v-if="selectedOption.credential === 'mapbox'" class="settings-field">
      <span>Mapbox Token</span>
      <input v-model.trim="draft.mapboxToken" type="password" autocomplete="off" placeholder="输入 pk. 开头的公开 Token" />
    </label>

    <template v-if="selectedOption.credential === 'custom'">
      <label class="settings-field">
        <span>XYZ 瓦片模板</span>
        <input
          v-model.trim="draft.customUrl"
          type="url"
          placeholder="https://.../{z}/{x}/{y}.png"
        />
      </label>
      <label class="settings-field">
        <span>来源署名（可选）</span>
        <input v-model.trim="draft.customCredit" type="text" placeholder="地图数据提供方" />
      </label>
      <p class="settings-hint">未来本地离线瓦片服务也从这里接入；浏览器不能直接读取磁盘文件夹。</p>
    </template>

    <button type="button" class="primary-button basemap-apply" @click="apply">应用地图</button>
    <p v-if="validationMessage || error" class="settings-message error">
      {{ validationMessage || error }}
    </p>
    <p v-else class="settings-message">{{ status }}</p>
    <p class="settings-privacy">Key 明文保存在当前浏览器，不写入项目文件。在线瓦片请求会将对应凭据发送给地图服务商，可能产生配额消耗；勿输入私密 Token。</p>
  </div>
</template>

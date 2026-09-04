<script setup lang="ts">
import { FAULT_RENDER_STYLES } from '../gis/faultLayers'

defineProps<{
  visible: boolean
  userAvailable: boolean
}>()
</script>

<template>
  <aside v-if="visible" class="fault-legend" aria-label="断层颜色说明">
    <div class="fault-legend-heading">
      <div>
        <p class="eyebrow">FAULTS</p>
        <strong>断层颜色说明</strong>
      </div>
      <span>约 50 m</span>
    </div>
    <ul>
      <li v-for="key in ['normal', 'sinistral', 'dextral'] as const" :key="key">
        <i :style="{ backgroundColor: FAULT_RENDER_STYLES[key].colorCss }"></i>
        <span>{{ FAULT_RENDER_STYLES[key].label }}</span>
        <small>{{ FAULT_RENDER_STYLES[key].widthPx }} px</small>
      </li>
      <li :class="{ unavailable: !userAvailable }">
        <i :style="{ backgroundColor: FAULT_RENDER_STYLES.user.colorCss }"></i>
        <span>{{ FAULT_RENDER_STYLES.user.label }}</span>
        <small>{{ userAvailable ? '3 px' : '未导入' }}</small>
      </li>
    </ul>
    <p>只显示核心区内部线段；约 300 km 内显示去重名称。</p>
  </aside>
</template>

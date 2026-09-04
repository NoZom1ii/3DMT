<script setup lang="ts">
defineProps<{
  opacity: number
}>()

const emit = defineEmits<{
  home: []
  'update:opacity': [value: number]
}>()

function updateOpacity(event: Event): void {
  emit('update:opacity', Number((event.target as HTMLInputElement).value))
}
</script>

<template>
  <div class="map-toolbar" aria-label="地图工具">
    <button type="button" class="tool-button" title="返回研究区" @click="emit('home')">
      <span aria-hidden="true">⌂</span>
      <span>研究区</span>
    </button>

    <div class="toolbar-divider"></div>

    <label class="opacity-control">
      <span>地球透明度</span>
      <input
        type="range"
        min="0.05"
        max="1"
        step="0.05"
        :value="opacity"
        aria-label="地球透明度"
        @input="updateOpacity"
      />
      <output>{{ Math.round(opacity * 100) }}%</output>
    </label>
  </div>
</template>

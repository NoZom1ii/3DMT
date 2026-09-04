<script setup lang="ts">
import type { VolumeRenderResult } from '../gis/resistivityVolume'

defineProps<{
  viewerReady: boolean
  modelLoaded: boolean
  loading: boolean
  utmEpsg: number | null
  spatialReady: boolean
  stationCount: number
  gridLineCount: number
  volumeLoading: boolean
  volumeResult: VolumeRenderResult | null
}>()
</script>

<template>
  <footer class="status-bar">
    <div>
      <span class="status-light" :class="{ ready: viewerReady }"></span>
      {{ viewerReady ? '三维视图已就绪' : '正在启动三维视图' }}
    </div>
    <div class="status-details">
      <span>数据：{{ loading ? '上传并解析中' : modelLoaded ? '当前模型已加载' : '未加载' }}</span>
      <span>地表：{{ spatialReady ? `${stationCount} 站 / ${gridLineCount} 网格线` : '待绘制' }}</span>
      <span>地下：{{ volumeLoading ? '分批绘制中' : volumeResult ? `第 ${volumeResult.firstVisibleLayerOneBased}～${volumeResult.maximumLayerOneBased} 层 / ${volumeResult.renderedCellCount.toLocaleString('zh-CN')} 格` : '待绘制' }}</span>
      <span>CRS：{{ utmEpsg ? `WGS84 / EPSG:${utmEpsg}` : '待加载' }}</span>
      <span>Visualization RC1 · 双阈值与高导候选</span>
    </div>
  </footer>
</template>

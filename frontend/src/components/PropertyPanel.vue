<script setup lang="ts">
import type {
  ConductorAnalysisResponse,
  CurrentModelSummary,
  StationFeature,
} from '../api/models'
import type { VolumeRenderResult } from '../gis/resistivityVolume'

defineProps<{
  viewerReady: boolean
  viewerError: string
  currentModel: CurrentModelSummary | null
  selectedStation: StationFeature | null
  volumeLoading: boolean
  volumeError: string
  volumeResult: VolumeRenderResult | null
  conductorAnalysis: ConductorAnalysisResponse | null
}>()

const integer = new Intl.NumberFormat('zh-CN')

function formatDistance(value: number): string {
  if (Math.abs(value) >= 1000) return `${(value / 1000).toFixed(2)} km`
  return `${value.toFixed(1)} m`
}

function formatResistivity(value: number): string {
  if (value >= 10_000) return value.toExponential(3)
  return value.toLocaleString('zh-CN', { maximumFractionDigits: 4 })
}

function formatBytes(size: number): string {
  return `${(size / 1024 / 1024).toFixed(2)} MB`
}

function formatThresholds(result: VolumeRenderResult): string {
  const parts: string[] = []
  if (result.conductiveThresholdOhmM !== null) {
    parts.push(`高导 ρ ≤ ${formatResistivity(result.conductiveThresholdOhmM)} Ω·m`)
  }
  if (result.resistiveThresholdOhmM !== null) {
    parts.push(`高阻 ρ ≥ ${formatResistivity(result.resistiveThresholdOhmM)} Ω·m`)
  }
  return parts.length ? parts.join('；') : '默认综合异常判断'
}

function formatOpacityRule(result: VolumeRenderResult): string {
  return result.conductiveThresholdOhmM === null &&
    result.resistiveThresholdOhmM === null
    ? '默认：高导70%→85%→100%；中间30%；高阻65%'
    : '筛选：阈值外隐藏；高导70%→85%→100%；高阻100%'
}
</script>

<template>
  <aside class="side-panel property-panel" aria-label="属性信息">
    <div class="panel-heading panel-title">
      <div>
        <p class="eyebrow">INSPECTOR</p>
        <h2>属性信息</h2>
      </div>
    </div>

    <details class="inspector-group" open>
      <summary><span><b>场景信息</b><small>引擎、坐标与数据源</small></span></summary>

      <dl class="property-list">
        <div>
          <dt>视图引擎</dt>
          <dd :class="viewerError ? 'value-error' : 'value-ok'">
            {{ viewerError ? '初始化异常' : viewerReady ? 'Cesium 已就绪' : '正在初始化' }}
          </dd>
        </div>
        <div>
          <dt>项目区域</dt>
          <dd>{{ currentModel ? '由当前模型自动定位' : '青藏高原研究方向（暂定视角）' }}</dd>
        </div>
        <div>
          <dt>坐标参考</dt>
          <dd>{{ currentModel ? `WGS84 / UTM EPSG:${currentModel.georeference.utm_epsg}` : '等待加载数据' }}</dd>
        </div>
        <div>
          <dt>数据源</dt>
          <dd>{{ currentModel ? '.rho + .dat 本机会话' : '尚未加载模型' }}</dd>
        </div>
        <div>
          <dt>当前选择</dt>
          <dd>{{ selectedStation?.properties.name ?? '无' }}</dd>
        </div>
      </dl>
    </details>

    <details v-if="selectedStation" class="inspector-group station-selection" open aria-live="polite">
      <summary><span><b>当前选中</b><small>{{ selectedStation.properties.name }}</small></span></summary>
      <div class="summary-heading">
        <div>
          <p class="eyebrow">SELECTED STATION</p>
          <h3>{{ selectedStation.properties.name }}</h3>
        </div>
        <span>测站</span>
      </div>
      <dl class="station-grid">
        <div>
          <dt>WGS84 经度</dt>
          <dd>{{ selectedStation.geometry.coordinates[0].toFixed(6) }}°</dd>
        </div>
        <div>
          <dt>WGS84 纬度</dt>
          <dd>{{ selectedStation.geometry.coordinates[1].toFixed(6) }}°</dd>
        </div>
        <div>
          <dt>局部北向坐标</dt>
          <dd>{{ selectedStation.properties.local_northing_m.toFixed(1) }} m</dd>
        </div>
        <div>
          <dt>局部东向坐标</dt>
          <dd>{{ selectedStation.properties.local_easting_m.toFixed(1) }} m</dd>
        </div>
        <div>
          <dt>配准残差</dt>
          <dd>{{ selectedStation.properties.georeference_residual_m.toFixed(1) }} m</dd>
        </div>
      </dl>
    </details>

    <details v-if="currentModel" class="inspector-group volume-summary" open aria-live="polite">
      <summary><span><b>地下模型状态</b><small>深度、筛选与候选</small></span></summary>
      <div class="summary-heading">
        <div>
          <p class="eyebrow">VISIBLE VOLUME</p>
          <h3>地下模型状态</h3>
        </div>
        <span :class="{ warning: volumeError }">
          {{ volumeLoading ? '绘制中' : volumeError ? '异常' : volumeResult ? '已就绪' : '等待' }}
        </span>
      </div>
      <dl v-if="volumeResult" class="summary-grid">
        <div>
          <dt>可见层</dt>
          <dd>{{ volumeResult.firstVisibleLayerOneBased }}～{{ volumeResult.maximumLayerOneBased }} 层</dd>
        </div>
        <div>
          <dt>高亮层</dt>
          <dd>第 {{ volumeResult.highlightedLayerOneBased }} 层</dd>
        </div>
        <div class="wide">
          <dt>高亮层深度</dt>
          <dd>{{ volumeResult.highlightedTopDepthM.toFixed(1) }}～{{ volumeResult.highlightedBottomDepthM.toFixed(1) }} m</dd>
        </div>
        <div>
          <dt>已绘制 / 候选</dt>
          <dd>{{ integer.format(volumeResult.renderedCellCount) }} / {{ integer.format(volumeResult.candidateCellCount) }}</dd>
        </div>
        <div>
          <dt>浅表隐藏</dt>
          <dd>{{ volumeResult.hiddenShallowLayerCount }} 层 / {{ integer.format(volumeResult.shallowHiddenCellCount) }} 格</dd>
        </div>
        <div>
          <dt>阈值隐藏</dt>
          <dd>{{ integer.format(volumeResult.thresholdHiddenCellCount) }} 格</dd>
        </div>
        <div class="wide">
          <dt>电阻率筛选</dt>
          <dd>{{ formatThresholds(volumeResult) }}</dd>
        </div>
        <div class="wide">
          <dt>MATLAB 对数色带</dt>
          <dd>{{ formatResistivity(volumeResult.colorMinimumOhmM) }}～{{ formatResistivity(volumeResult.colorMaximumOhmM) }} Ω·m</dd>
        </div>
        <div class="wide">
          <dt>透明度规则</dt>
          <dd>{{ formatOpacityRule(volumeResult) }}</dd>
        </div>
        <div class="wide">
          <dt>最近显示更新</dt>
          <dd>{{ (volumeResult.elapsedMs / 1000).toFixed(2) }} s</dd>
        </div>
      </dl>
      <div v-if="conductorAnalysis" class="warning-list">
        <p>
          已标注 {{ conductorAnalysis.candidate_count }} 个稳定高导候选（C1～C{{ conductorAnalysis.candidate_count }}）；
          固定核心/包络阈值为 {{ conductorAnalysis.parameters.core_threshold_ohm_m }} / {{ conductorAnalysis.parameters.envelope_threshold_ohm_m }} Ω·m。
        </p>
        <p>当前仅基于核心区自动识别，接触分析边界的对象仍属于临时候选。</p>
      </div>
      <p v-else-if="volumeError" class="volume-summary-message error">{{ volumeError }}</p>
      <p v-else class="volume-summary-message">{{ volumeLoading ? '正在分批准备立方体并等待 GPU 编译。' : '尚未生成地下模型。' }}</p>
    </details>

    <details v-if="currentModel" class="inspector-group model-summary">
      <summary><span><b>当前模型摘要</b><small>网格、文件与质量信息</small></span></summary>
      <div class="summary-heading">
        <div>
          <p class="eyebrow">CURRENT MODEL</p>
          <h3>当前模型摘要</h3>
        </div>
        <span>{{ currentModel.warnings.length ? `${currentModel.warnings.length} 条警告` : '校验通过' }}</span>
      </div>

      <dl class="summary-grid">
        <div>
          <dt>模型网格</dt>
          <dd>
            {{ currentModel.grid.shape.depth }} × {{ currentModel.grid.shape.northing }} ×
            {{ currentModel.grid.shape.easting }}
          </dd>
        </div>
        <div>
          <dt>总单元格</dt>
          <dd>{{ integer.format(currentModel.grid.total_cell_count) }}</dd>
        </div>
        <div>
          <dt>地下层数</dt>
          <dd>{{ currentModel.grid.shape.depth }} 层</dd>
        </div>
        <div>
          <dt>模型底部</dt>
          <dd>{{ formatDistance(currentModel.grid.bottom_depth_m) }}</dd>
        </div>
        <div>
          <dt>严格显示边界</dt>
          <dd>
            ≤ {{ formatDistance(currentModel.grid.display_limit.depth_limit_m) }} / 最多第
            {{ currentModel.grid.display_limit.maximum_layer_one_based }} 层
          </dd>
        </div>
        <div>
          <dt>核心区</dt>
          <dd>{{ currentModel.core.northing.cell_count }} × {{ currentModel.core.easting.cell_count }}</dd>
        </div>
        <div>
          <dt>核心单层</dt>
          <dd>{{ integer.format(currentModel.core.horizontal_cell_count) }} 格</dd>
        </div>
        <div>
          <dt>测站</dt>
          <dd>{{ currentModel.data.station_count }} 个</dd>
        </div>
        <div>
          <dt>周期 / 记录</dt>
          <dd>{{ currentModel.data.period_count }} / {{ integer.format(currentModel.data.record_count) }}</dd>
        </div>
        <div>
          <dt>电阻率</dt>
          <dd>
            {{ formatResistivity(currentModel.grid.resistivity.minimum_ohm_m) }}～
            {{ formatResistivity(currentModel.grid.resistivity.maximum_ohm_m) }} Ω·m
          </dd>
        </div>
        <div>
          <dt>坐标残差</dt>
          <dd>
            平均 {{ currentModel.georeference.residual.mean_m.toFixed(1) }} m / 最大
            {{ currentModel.georeference.residual.maximum_m.toFixed(1) }} m
          </dd>
        </div>
        <div class="wide">
          <dt>.rho</dt>
          <dd>{{ currentModel.files.rho.name }} · {{ formatBytes(currentModel.files.rho.size_bytes) }}</dd>
        </div>
        <div class="wide">
          <dt>.dat</dt>
          <dd>{{ currentModel.files.dat.name }} · {{ formatBytes(currentModel.files.dat.size_bytes) }}</dd>
        </div>
      </dl>

      <div v-if="currentModel.warnings.length" class="warning-list">
        <p v-for="warning in currentModel.warnings" :key="warning.code">{{ warning.message }}</p>
      </div>
    </details>

    <section v-else class="empty-selection">
      <div class="empty-glyph" aria-hidden="true">◇</div>
      <h3>未选择空间对象</h3>
      <p>从左侧选择一组 .rho 与 .dat，成功解析后这里会显示模型摘要。</p>
    </section>

    <section v-if="viewerError" class="error-card">
      <strong>视图加载失败</strong>
      <p>{{ viewerError }}</p>
    </section>
  </aside>
</template>

import {
  Color,
  Credit,
  GridImageryProvider,
  ImageryLayer,
  type ImageryProvider,
  UrlTemplateImageryProvider,
  type Viewer,
} from 'cesium'

export type BasemapId =
  | 'offline-grid'
  | 'tianditu-imagery'
  | 'tianditu-vector'
  | 'mapbox-satellite'
  | 'mapbox-streets'
  | 'custom-xyz'

export interface BasemapSettings {
  id: BasemapId
  tiandituKey: string
  mapboxToken: string
  customUrl: string
  customCredit: string
}

export interface BasemapOption {
  id: BasemapId
  label: string
  description: string
  credential: 'none' | 'tianditu' | 'mapbox' | 'custom'
}

export const BASEMAP_OPTIONS: readonly BasemapOption[] = [
  {
    id: 'offline-grid',
    label: '内置网格地球',
    description: '无需网络；作为所有在线图层的安全后备。',
    credential: 'none',
  },
  {
    id: 'tianditu-imagery',
    label: '天地图 · 影像',
    description: '影像底图与中文影像注记，需要天地图 Key。',
    credential: 'tianditu',
  },
  {
    id: 'tianditu-vector',
    label: '天地图 · 矢量',
    description: '矢量底图与中文注记，需要天地图 Key。',
    credential: 'tianditu',
  },
  {
    id: 'mapbox-satellite',
    label: 'Mapbox · 卫星',
    description: 'Satellite Streets v12，需要公开访问 Token。',
    credential: 'mapbox',
  },
  {
    id: 'mapbox-streets',
    label: 'Mapbox · 街道',
    description: 'Streets v12，需要公开访问 Token。',
    credential: 'mapbox',
  },
  {
    id: 'custom-xyz',
    label: '自定义 XYZ 瓦片',
    description: '输入含 {z}、{x}、{y} 的在线或本地服务地址。',
    credential: 'custom',
  },
] as const

const STORAGE_KEY = 'mt3d-basemap-settings-v1'

export const DEFAULT_BASEMAP_SETTINGS: BasemapSettings = {
  id: 'offline-grid',
  tiandituKey: '',
  mapboxToken: '',
  customUrl: '',
  customCredit: '',
}

export function loadBasemapSettings(): BasemapSettings {
  try {
    const stored = localStorage.getItem(STORAGE_KEY)
    if (!stored) return { ...DEFAULT_BASEMAP_SETTINGS }
    const parsed = JSON.parse(stored) as Partial<BasemapSettings> | null
    if (!parsed || typeof parsed !== 'object') return { ...DEFAULT_BASEMAP_SETTINGS }
    const knownId = BASEMAP_OPTIONS.some((option) => option.id === parsed.id)
    return {
      ...DEFAULT_BASEMAP_SETTINGS,
      id: knownId ? (parsed.id as BasemapId) : 'offline-grid',
      tiandituKey: typeof parsed.tiandituKey === 'string' ? parsed.tiandituKey : '',
      mapboxToken: typeof parsed.mapboxToken === 'string' ? parsed.mapboxToken : '',
      customUrl: typeof parsed.customUrl === 'string' ? parsed.customUrl : '',
      customCredit: typeof parsed.customCredit === 'string' ? parsed.customCredit : '',
    }
  } catch {
    return { ...DEFAULT_BASEMAP_SETTINGS }
  }
}

export function saveBasemapSettings(settings: BasemapSettings): void {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(settings))
}

export function createFallbackGridProvider(): GridImageryProvider {
  return new GridImageryProvider({
    backgroundColor: Color.fromCssColorString('#d9e1e8'),
    color: Color.fromCssColorString('#7d8d9d'),
    glowColor: Color.fromCssColorString('#eef2f6'),
    cells: 12,
    canvasSize: 512,
  })
}

export function validateBasemapSettings(settings: BasemapSettings): string {
  const option = BASEMAP_OPTIONS.find((item) => item.id === settings.id)
  if (!option) return '请选择有效的地图源。'
  if (option.credential === 'tianditu' && !settings.tiandituKey.trim()) {
    return '使用天地图前需要填写 Key。'
  }
  if (option.credential === 'mapbox' && !settings.mapboxToken.trim()) {
    return '使用 Mapbox 前需要填写公开访问 Token。'
  }
  if (option.credential === 'mapbox' && !settings.mapboxToken.trim().startsWith('pk.')) {
    return '请使用 pk. 开头的公开 Token，不要在浏览器中输入私密 Token。'
  }
  if (option.credential === 'custom') {
    const url = settings.customUrl.trim()
    if (!url) return '请填写自定义瓦片地址。'
    if (!['{z}', '{x}', '{y}'].every((tag) => url.includes(tag))) {
      return '自定义地址必须同时包含 {z}、{x}、{y}。'
    }
    try {
      const parsed = new URL(url)
      if (!['https:', 'http:'].includes(parsed.protocol) || parsed.username || parsed.password) {
        return '请使用不含用户名和密码的 HTTP/HTTPS 瓦片服务地址。'
      }
    } catch {
      return '瓦片地址无效，请输入完整的 HTTP/HTTPS 地址。'
    }
  }
  return ''
}

function templateProvider(
  url: string,
  credit: string,
  maximumLevel = 18,
): UrlTemplateImageryProvider {
  return new UrlTemplateImageryProvider({
    url,
    credit: new Credit(credit.replace(/[&<>"']/g, (character) => ({
      '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
    })[character] ?? character)),
    maximumLevel,
    enablePickFeatures: false,
  })
}

function tiandituProvider(layer: string, key: string): ImageryProvider {
  const query =
    'SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0&STYLE=default' +
    `&LAYER=${layer}&TILEMATRIXSET=w&FORMAT=tiles` +
    '&TILEMATRIX={z}&TILEROW={y}&TILECOL={x}' +
    `&tk=${encodeURIComponent(key)}`
  return templateProvider(
    `https://t0.tianditu.gov.cn/${layer}_w/wmts?${query}`,
    '天地图',
  )
}

function providersFor(settings: BasemapSettings): ImageryProvider[] {
  const tdtKey = settings.tiandituKey.trim()
  const mapboxToken = encodeURIComponent(settings.mapboxToken.trim())
  switch (settings.id) {
    case 'offline-grid':
      return []
    case 'tianditu-imagery':
      return [tiandituProvider('img', tdtKey), tiandituProvider('cia', tdtKey)]
    case 'tianditu-vector':
      return [tiandituProvider('vec', tdtKey), tiandituProvider('cva', tdtKey)]
    case 'mapbox-satellite':
      return [
        templateProvider(
          `https://api.mapbox.com/styles/v1/mapbox/satellite-streets-v12/tiles/256/{z}/{x}/{y}?access_token=${mapboxToken}`,
          '© Mapbox © OpenStreetMap',
          20,
        ),
      ]
    case 'mapbox-streets':
      return [
        templateProvider(
          `https://api.mapbox.com/styles/v1/mapbox/streets-v12/tiles/256/{z}/{x}/{y}?access_token=${mapboxToken}`,
          '© Mapbox © OpenStreetMap',
          20,
        ),
      ]
    case 'custom-xyz':
      return [
        templateProvider(
          settings.customUrl.trim(),
          settings.customCredit.trim() || '用户配置的瓦片图层',
        ),
      ]
  }
}

const activeLayers = new WeakMap<Viewer, ImageryLayer[]>()

export function applyBasemap(
  viewer: Viewer,
  settings: BasemapSettings,
  onError?: (message: string) => void,
): void {
  const validationError = validateBasemapSettings(settings)
  if (validationError) throw new Error(validationError)
  const providers = providersFor(settings)

  for (const layer of activeLayers.get(viewer) ?? []) {
    viewer.imageryLayers.remove(layer, true)
  }

  const layers: ImageryLayer[] = []
  for (const provider of providers) {
    let errorReported = false
    provider.errorEvent.addEventListener(() => {
      if (activeLayers.get(viewer) !== layers) return
      if (errorReported) return
      errorReported = true
      onError?.('地图瓦片加载失败；请检查网络、Key和服务权限。内置网格后备仍保留。')
    })
    layers.push(viewer.imageryLayers.addImageryProvider(provider))
  }
  activeLayers.set(viewer, layers)
  viewer.scene.requestRender()
}

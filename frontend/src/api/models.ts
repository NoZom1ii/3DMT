export interface UploadedFileSummary {
  name: string
  size_bytes: number
}

export interface ModelShapeSummary {
  depth: number
  northing: number
  easting: number
}

export interface ApiWarning {
  code: string
  message: string
}

export interface CurrentModelSummary {
  id: string
  loaded_at: string
  files: {
    rho: UploadedFileSummary
    dat: UploadedFileSummary
  }
  grid: {
    shape: ModelShapeSummary
    total_cell_count: number
    bottom_depth_m: number
    source_rotation_deg: number
    resistivity: {
      minimum_ohm_m: number
      maximum_ohm_m: number
    }
    display_limit: {
      depth_limit_m: number
      maximum_layer_one_based: number
      bottom_depth_m: number
    }
  }
  data: {
    station_count: number
    period_count: number
    record_count: number
    components: string[]
  }
  core: {
    definition: string
    northing: {
      first_cell_one_based: number
      last_cell_one_based: number
      cell_count: number
      cell_width_m: number
      edge_range_m: [number, number]
    }
    easting: {
      first_cell_one_based: number
      last_cell_one_based: number
      cell_count: number
      cell_width_m: number
      edge_range_m: [number, number]
    }
    horizontal_cell_count: number
    width_northing_m: number
    width_easting_m: number
  }
  station_coverage: {
    total: number
    in_full_model: number
    outside_full_model: number
    in_core: number
    outside_core: number
  }
  georeference: {
    method: string
    utm_epsg: number
    scale: number
    rotation_deg: number
    translation_easting_m: number
    translation_northing_m: number
    residual: {
      mean_m: number
      median_m: number
      p95_m: number
      maximum_m: number
    }
  }
  warnings: ApiWarning[]
}

export interface StationFeatureProperties {
  feature_type: 'station'
  name: string
  local_northing_m: number
  local_easting_m: number
  source_local_z_m: number
  georeference_residual_m: number
}

export interface StationFeature {
  type: 'Feature'
  id: string
  geometry: {
    type: 'Point'
    coordinates: [number, number]
  }
  properties: StationFeatureProperties
}

export interface StationLayerResponse {
  type: 'FeatureCollection'
  model_id: string
  crs_note: 'RFC 7946 WGS84 longitude/latitude'
  feature_count: number
  bbox: [number, number, number, number]
  features: StationFeature[]
}

export interface SurfaceGridLineFeature {
  type: 'Feature'
  id: string
  geometry: {
    type: 'LineString'
    coordinates: Array<[number, number]>
  }
  properties: {
    feature_type: 'surface_grid_line'
    edge_axis: 'northing' | 'easting'
    edge_index_zero_based: number
    outer_boundary: boolean
  }
}

export interface SurfaceGridLayerResponse {
  type: 'FeatureCollection'
  model_id: string
  crs_note: 'RFC 7946 WGS84 longitude/latitude'
  cell_counts: {
    northing: number
    easting: number
    total: number
  }
  line_count: number
  bbox: [number, number, number, number]
  features: SurfaceGridLineFeature[]
}

export type BuiltInFaultCategory = 'normal' | 'sinistral' | 'dextral'

export interface BuiltInFaultFeature {
  type: 'Feature'
  id: string
  geometry: {
    type: 'LineString'
    coordinates: Array<[number, number]>
  }
  properties: {
    feature_type: 'fault'
    source_kind: 'builtin'
    source_dataset: 'HimaTibetMap-1.0'
    category: BuiltInFaultCategory
    category_label: string
    name: string | null
    source: string | null
    original_type: string | null
    original_ltype: string | null
  }
}

export interface BuiltInFaultLayerResponse {
  type: 'FeatureCollection'
  model_id: string
  crs_note: 'RFC 7946 WGS84 longitude/latitude'
  source_dataset: 'HimaTibetMap-1.0'
  query_scale_factor: number
  selection_policy: 'intersects_query_bbox_return_full_geometry'
  query_bbox: [number, number, number, number]
  bbox: [number, number, number, number] | null
  source_feature_counts: Record<BuiltInFaultCategory, number>
  feature_counts: Record<BuiltInFaultCategory, number>
  feature_count: number
  features: BuiltInFaultFeature[]
}

export interface UserFaultFiles {
  shp: File
  shx: File
  dbf: File
  prj: File
  cpg: File | null
}

export interface UserFaultFeature {
  type: 'Feature'
  id: string
  geometry:
    | {
        type: 'LineString'
        coordinates: Array<[number, number]>
      }
    | {
        type: 'MultiLineString'
        coordinates: Array<Array<[number, number]>>
      }
  properties: {
    feature_type: 'fault'
    source_kind: 'user'
    category: 'user'
    category_label: '断层'
    name: string
    source_record_one_based: number
  }
}

export interface UserFaultLayerResponse {
  type: 'FeatureCollection'
  model_id: string
  crs_note: 'RFC 7946 WGS84 longitude/latitude'
  source_dataset_name: string
  source_crs_name: string
  source_crs_authority: string | null
  target_crs: 'EPSG:4326'
  text_encoding: string
  encoding_source: 'cpg' | 'utf8_fallback'
  name_field: string | null
  files: {
    shp: UploadedFileSummary
    shx: UploadedFileSummary
    dbf: UploadedFileSummary
    prj: UploadedFileSummary
    cpg: UploadedFileSummary | null
  }
  query_scale_factor: number
  selection_policy: 'intersects_query_bbox_return_full_geometry'
  query_bbox: [number, number, number, number]
  bbox: [number, number, number, number] | null
  source_feature_count: number
  source_part_count: number
  source_point_count: number
  source_geometry_counts: {
    line_string: number
    multi_line_string: number
  }
  feature_count: number
  part_count: number
  point_count: number
  geometry_counts: {
    line_string: number
    multi_line_string: number
  }
  features: UserFaultFeature[]
}

interface UserFaultStateResponse {
  status: 'loaded' | 'empty'
  model_id: string
  layer: UserFaultLayerResponse | null
}

interface ClearUserFaultResponse {
  status: 'cleared'
  model_id: string
  had_user_faults: boolean
}

export interface ResistivityVolumeLayer {
  layer_one_based: number
  top_depth_m: number
  bottom_depth_m: number
  thickness_m: number
  cell_count: number
  resistivity_ohm_m: number[]
}

export interface ResistivityVolumeResponse {
  model_id: string
  crs_note: 'RFC 7946 WGS84 longitude/latitude'
  value_domain: 'linear'
  units: 'ohm m'
  array_axis_order: 'depth, northing, easting'
  horizontal_flatten_order: 'northing-major, easting-minor'
  maximum_layer_one_based: number
  total_cell_count: number
  grid: {
    node_shape: [number, number]
    cell_shape: [number, number]
    northing_cell_width_m: number
    easting_cell_width_m: number
    node_longitude_deg: number[]
    node_latitude_deg: number[]
  }
  layers: ResistivityVolumeLayer[]
  statistics: {
    minimum_ohm_m: number
    maximum_ohm_m: number
  }
}

export interface ConductorCandidate {
  display_id: string
  cell_count: number
  core_cell_count: number
  shell_cell_count: number
  interior_cell_count: number
  layer_count: number
  top_layer_one_based: number
  bottom_layer_one_based: number
  top_depth_m: number
  bottom_depth_m: number
  volume_m3: number
  centroid: {
    longitude_deg: number
    latitude_deg: number
    depth_m: number
  }
  label_position: {
    longitude_deg: number
    latitude_deg: number
    depth_m: number
  }
  resistivity: {
    minimum_ohm_m: number
    maximum_ohm_m: number
    mean_ohm_m: number
  }
  touches_analysis_boundary: boolean
}

export interface ConductorAnalysisResponse {
  model_id: string
  status: 'provisional_candidate_analysis'
  mask_status: 'core_region_only'
  analysis_depth_policy: 'complete_layers_not_deeper_than_200_km'
  numbering_policy: 'west_to_east_then_north_to_south'
  analysis_layer_count: number
  analysis_bottom_depth_m: number
  candidate_count: number
  parameters: {
    core_threshold_ohm_m: number
    envelope_threshold_ohm_m: number
    connectivity: 'face_6'
    minimum_cell_count: number
    minimum_core_cell_count: number
    minimum_layer_count: number
    minimum_volume_m3: number
  }
  candidates: ConductorCandidate[]
}

interface LoadModelResponse {
  status: 'loaded'
  model: CurrentModelSummary
}

interface CurrentModelResponse {
  status: 'loaded' | 'empty'
  model: CurrentModelSummary | null
}

interface ClearModelResponse {
  status: 'cleared'
  had_model: boolean
}

function errorFromPayload(payload: unknown, fallback: string): Error {
  if (typeof payload !== 'object' || payload === null || !('detail' in payload)) {
    return new Error(fallback)
  }
  const detail = payload.detail
  if (typeof detail === 'string') return new Error(detail)
  if (
    typeof detail === 'object' &&
    detail !== null &&
    'message' in detail &&
    typeof detail.message === 'string'
  ) {
    return new Error(detail.message)
  }
  return new Error(fallback)
}

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(url, init)
  } catch {
    throw new Error('无法连接本机后端，请确认 FastAPI 已在 127.0.0.1:8000 启动。')
  }

  const payload: unknown = await response.json().catch(() => null)
  if (!response.ok) {
    throw errorFromPayload(payload, `后端请求失败（HTTP ${response.status}）。`)
  }
  return payload as T
}

export async function fetchCurrentModel(): Promise<CurrentModelSummary | null> {
  const response = await requestJson<CurrentModelResponse>('/api/models/current')
  return response.model
}

export async function fetchStationLayer(): Promise<StationLayerResponse> {
  return requestJson<StationLayerResponse>('/api/models/current/stations')
}

export async function fetchSurfaceGridLayer(): Promise<SurfaceGridLayerResponse> {
  return requestJson<SurfaceGridLayerResponse>(
    '/api/models/current/surface-grid',
  )
}

export async function fetchBuiltInFaults(): Promise<BuiltInFaultLayerResponse> {
  return requestJson<BuiltInFaultLayerResponse>(
    '/api/models/current/faults/builtin',
  )
}

export async function fetchCurrentUserFaults(): Promise<UserFaultStateResponse> {
  return requestJson<UserFaultStateResponse>('/api/models/current/faults/user')
}

export async function loadUserFaultFiles(
  files: UserFaultFiles,
): Promise<UserFaultStateResponse> {
  const form = new FormData()
  form.append('shp_file', files.shp)
  form.append('shx_file', files.shx)
  form.append('dbf_file', files.dbf)
  form.append('prj_file', files.prj)
  if (files.cpg) form.append('cpg_file', files.cpg)
  return requestJson<UserFaultStateResponse>('/api/models/current/faults/user', {
    method: 'POST',
    body: form,
  })
}

export async function clearCurrentUserFaults(): Promise<ClearUserFaultResponse> {
  return requestJson<ClearUserFaultResponse>('/api/models/current/faults/user', {
    method: 'DELETE',
  })
}

export async function fetchResistivityVolume(
  maximumLayer: number,
): Promise<ResistivityVolumeResponse> {
  const query = new URLSearchParams({ maximum_layer: String(maximumLayer) })
  return requestJson<ResistivityVolumeResponse>(
    `/api/models/current/resistivity-volume?${query}`,
  )
}

export async function fetchConductorAnalysis(): Promise<ConductorAnalysisResponse> {
  return requestJson<ConductorAnalysisResponse>('/api/models/current/conductors')
}

export async function loadModelFiles(
  rhoFile: File,
  datFile: File,
): Promise<CurrentModelSummary> {
  const form = new FormData()
  form.append('rho_file', rhoFile)
  form.append('dat_file', datFile)
  const response = await requestJson<LoadModelResponse>('/api/models/load', {
    method: 'POST',
    body: form,
  })
  return response.model
}

export async function clearCurrentModel(): Promise<boolean> {
  const response = await requestJson<ClearModelResponse>('/api/models/current', {
    method: 'DELETE',
  })
  return response.had_model
}

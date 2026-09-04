from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class UploadedFileSummary(BaseModel):
    name: str
    size_bytes: int = Field(ge=1)


class ModelFilesSummary(BaseModel):
    rho: UploadedFileSummary
    dat: UploadedFileSummary


class ModelShapeSummary(BaseModel):
    depth: int = Field(gt=0)
    northing: int = Field(gt=0)
    easting: int = Field(gt=0)


class ResistivityRangeSummary(BaseModel):
    minimum_ohm_m: float = Field(gt=0)
    maximum_ohm_m: float = Field(gt=0)


class DisplayLimitSummary(BaseModel):
    depth_limit_m: float = Field(gt=0)
    maximum_layer_one_based: int = Field(ge=0)
    bottom_depth_m: float = Field(ge=0)


class GridSummary(BaseModel):
    shape: ModelShapeSummary
    total_cell_count: int = Field(gt=0)
    bottom_depth_m: float = Field(gt=0)
    source_rotation_deg: float
    resistivity: ResistivityRangeSummary
    display_limit: DisplayLimitSummary


class CoreAxisSummary(BaseModel):
    first_cell_one_based: int = Field(gt=0)
    last_cell_one_based: int = Field(gt=0)
    cell_count: int = Field(gt=0)
    cell_width_m: float = Field(gt=0)
    edge_range_m: tuple[float, float]


class CoreSummary(BaseModel):
    definition: str
    northing: CoreAxisSummary
    easting: CoreAxisSummary
    horizontal_cell_count: int = Field(gt=0)
    width_northing_m: float = Field(gt=0)
    width_easting_m: float = Field(gt=0)


class DataSummary(BaseModel):
    station_count: int = Field(gt=0)
    period_count: int = Field(gt=0)
    record_count: int = Field(gt=0)
    components: tuple[str, ...]


class StationCoverageSummary(BaseModel):
    total: int = Field(gt=0)
    in_full_model: int = Field(ge=0)
    outside_full_model: int = Field(ge=0)
    in_core: int = Field(ge=0)
    outside_core: int = Field(ge=0)


class ResidualSummary(BaseModel):
    mean_m: float = Field(ge=0)
    median_m: float = Field(ge=0)
    p95_m: float = Field(ge=0)
    maximum_m: float = Field(ge=0)


class GeoreferenceSummary(BaseModel):
    method: str
    utm_epsg: int
    scale: float = Field(gt=0)
    rotation_deg: float
    translation_easting_m: float
    translation_northing_m: float
    residual: ResidualSummary


class ApiWarning(BaseModel):
    code: str
    message: str


class CurrentModelSummary(BaseModel):
    id: str
    loaded_at: datetime
    files: ModelFilesSummary
    grid: GridSummary
    data: DataSummary
    core: CoreSummary
    station_coverage: StationCoverageSummary
    georeference: GeoreferenceSummary
    warnings: tuple[ApiWarning, ...]


class HealthResponse(BaseModel):
    status: Literal["ok"]
    service: str
    active_model: bool


class LoadModelResponse(BaseModel):
    status: Literal["loaded"]
    model: CurrentModelSummary


class CurrentModelResponse(BaseModel):
    status: Literal["loaded", "empty"]
    model: CurrentModelSummary | None


class ClearModelResponse(BaseModel):
    status: Literal["cleared"]
    had_model: bool


class ApiErrorDetail(BaseModel):
    code: str
    message: str


class ApiErrorResponse(BaseModel):
    detail: ApiErrorDetail


class Wgs84PointGeometry(BaseModel):
    type: Literal["Point"] = "Point"
    coordinates: tuple[float, float]


class StationFeatureProperties(BaseModel):
    feature_type: Literal["station"] = "station"
    name: str
    local_northing_m: float
    local_easting_m: float
    source_local_z_m: float
    georeference_residual_m: float = Field(ge=0)


class StationFeature(BaseModel):
    type: Literal["Feature"] = "Feature"
    id: str
    geometry: Wgs84PointGeometry
    properties: StationFeatureProperties


class StationLayerResponse(BaseModel):
    type: Literal["FeatureCollection"] = "FeatureCollection"
    model_id: str
    crs_note: Literal["RFC 7946 WGS84 longitude/latitude"] = (
        "RFC 7946 WGS84 longitude/latitude"
    )
    feature_count: int = Field(gt=0)
    bbox: tuple[float, float, float, float]
    features: tuple[StationFeature, ...]


class Wgs84LineStringGeometry(BaseModel):
    type: Literal["LineString"] = "LineString"
    coordinates: tuple[tuple[float, float], ...]


class Wgs84MultiLineStringGeometry(BaseModel):
    type: Literal["MultiLineString"] = "MultiLineString"
    coordinates: tuple[tuple[tuple[float, float], ...], ...]


class SurfaceGridLineProperties(BaseModel):
    feature_type: Literal["surface_grid_line"] = "surface_grid_line"
    edge_axis: Literal["northing", "easting"]
    edge_index_zero_based: int = Field(ge=0)
    outer_boundary: bool


class SurfaceGridLineFeature(BaseModel):
    type: Literal["Feature"] = "Feature"
    id: str
    geometry: Wgs84LineStringGeometry
    properties: SurfaceGridLineProperties


class SurfaceGridCellCounts(BaseModel):
    northing: int = Field(gt=0)
    easting: int = Field(gt=0)
    total: int = Field(gt=0)


class SurfaceGridLayerResponse(BaseModel):
    type: Literal["FeatureCollection"] = "FeatureCollection"
    model_id: str
    crs_note: Literal["RFC 7946 WGS84 longitude/latitude"] = (
        "RFC 7946 WGS84 longitude/latitude"
    )
    cell_counts: SurfaceGridCellCounts
    line_count: int = Field(gt=0)
    bbox: tuple[float, float, float, float]
    features: tuple[SurfaceGridLineFeature, ...]


FaultCategory = Literal["normal", "sinistral", "dextral"]


class FaultFeatureProperties(BaseModel):
    feature_type: Literal["fault"] = "fault"
    source_kind: Literal["builtin"] = "builtin"
    source_dataset: Literal["HimaTibetMap-1.0"] = "HimaTibetMap-1.0"
    category: FaultCategory
    category_label: str
    name: str | None
    source: str | None
    original_type: str | None
    original_ltype: str | None


class FaultFeature(BaseModel):
    type: Literal["Feature"] = "Feature"
    id: str
    geometry: Wgs84LineStringGeometry
    properties: FaultFeatureProperties


class FaultCategoryCounts(BaseModel):
    normal: int = Field(ge=0)
    sinistral: int = Field(ge=0)
    dextral: int = Field(ge=0)


class BuiltInFaultLayerResponse(BaseModel):
    type: Literal["FeatureCollection"] = "FeatureCollection"
    model_id: str
    crs_note: Literal["RFC 7946 WGS84 longitude/latitude"] = (
        "RFC 7946 WGS84 longitude/latitude"
    )
    source_dataset: Literal["HimaTibetMap-1.0"] = "HimaTibetMap-1.0"
    query_scale_factor: float = Field(ge=1)
    selection_policy: Literal["intersects_query_bbox_return_full_geometry"]
    query_bbox: tuple[float, float, float, float]
    bbox: tuple[float, float, float, float] | None
    source_feature_counts: FaultCategoryCounts
    feature_counts: FaultCategoryCounts
    feature_count: int = Field(ge=0)
    features: tuple[FaultFeature, ...]


class UserFaultFilesSummary(BaseModel):
    shp: UploadedFileSummary
    shx: UploadedFileSummary
    dbf: UploadedFileSummary
    prj: UploadedFileSummary
    cpg: UploadedFileSummary | None


class UserFaultGeometryCounts(BaseModel):
    line_string: int = Field(ge=0)
    multi_line_string: int = Field(ge=0)


class UserFaultFeatureProperties(BaseModel):
    feature_type: Literal["fault"] = "fault"
    source_kind: Literal["user"] = "user"
    category: Literal["user"] = "user"
    category_label: Literal["断层"] = "断层"
    name: str
    source_record_one_based: int = Field(gt=0)


class UserFaultFeature(BaseModel):
    type: Literal["Feature"] = "Feature"
    id: str
    geometry: Wgs84LineStringGeometry | Wgs84MultiLineStringGeometry
    properties: UserFaultFeatureProperties


class UserFaultLayerResponse(BaseModel):
    type: Literal["FeatureCollection"] = "FeatureCollection"
    model_id: str
    crs_note: Literal["RFC 7946 WGS84 longitude/latitude"] = (
        "RFC 7946 WGS84 longitude/latitude"
    )
    source_dataset_name: str
    source_crs_name: str
    source_crs_authority: str | None
    target_crs: Literal["EPSG:4326"] = "EPSG:4326"
    text_encoding: str
    encoding_source: Literal["cpg", "utf8_fallback"]
    name_field: str | None
    files: UserFaultFilesSummary
    query_scale_factor: float = Field(ge=1)
    selection_policy: Literal["intersects_query_bbox_return_full_geometry"]
    query_bbox: tuple[float, float, float, float]
    bbox: tuple[float, float, float, float] | None
    source_feature_count: int = Field(ge=0)
    source_part_count: int = Field(ge=0)
    source_point_count: int = Field(ge=0)
    source_geometry_counts: UserFaultGeometryCounts
    feature_count: int = Field(ge=0)
    part_count: int = Field(ge=0)
    point_count: int = Field(ge=0)
    geometry_counts: UserFaultGeometryCounts
    features: tuple[UserFaultFeature, ...]


class UserFaultStateResponse(BaseModel):
    status: Literal["loaded", "empty"]
    model_id: str
    layer: UserFaultLayerResponse | None


class ClearUserFaultResponse(BaseModel):
    status: Literal["cleared"] = "cleared"
    model_id: str
    had_user_faults: bool


class ResistivityVolumeGrid(BaseModel):
    node_shape: tuple[int, int]
    cell_shape: tuple[int, int]
    northing_cell_width_m: float = Field(gt=0)
    easting_cell_width_m: float = Field(gt=0)
    node_longitude_deg: tuple[float, ...]
    node_latitude_deg: tuple[float, ...]


class ResistivityVolumeLayer(BaseModel):
    layer_one_based: int = Field(gt=0)
    top_depth_m: float = Field(ge=0)
    bottom_depth_m: float = Field(gt=0)
    thickness_m: float = Field(gt=0)
    cell_count: int = Field(gt=0)
    resistivity_ohm_m: tuple[float, ...]


class ResistivityVolumeStatistics(BaseModel):
    minimum_ohm_m: float = Field(gt=0)
    maximum_ohm_m: float = Field(gt=0)


class ResistivityVolumeResponse(BaseModel):
    model_id: str
    crs_note: Literal["RFC 7946 WGS84 longitude/latitude"] = (
        "RFC 7946 WGS84 longitude/latitude"
    )
    value_domain: Literal["linear"] = "linear"
    units: Literal["ohm m"] = "ohm m"
    array_axis_order: Literal["depth, northing, easting"] = (
        "depth, northing, easting"
    )
    horizontal_flatten_order: Literal["northing-major, easting-minor"] = (
        "northing-major, easting-minor"
    )
    maximum_layer_one_based: int = Field(gt=0)
    total_cell_count: int = Field(gt=0)
    grid: ResistivityVolumeGrid
    layers: tuple[ResistivityVolumeLayer, ...]
    statistics: ResistivityVolumeStatistics


class ConductorAnalysisParameters(BaseModel):
    core_threshold_ohm_m: float = Field(gt=0)
    envelope_threshold_ohm_m: float = Field(gt=0)
    connectivity: Literal["face_6"] = "face_6"
    minimum_cell_count: int = Field(gt=0)
    minimum_core_cell_count: int = Field(gt=0)
    minimum_layer_count: int = Field(gt=0)
    minimum_volume_m3: float = Field(gt=0)


class ConductorPosition(BaseModel):
    longitude_deg: float
    latitude_deg: float
    depth_m: float = Field(ge=0)


class ConductorResistivityStatistics(BaseModel):
    minimum_ohm_m: float = Field(gt=0)
    maximum_ohm_m: float = Field(gt=0)
    mean_ohm_m: float = Field(gt=0)


class ConductorCandidate(BaseModel):
    display_id: str
    cell_count: int = Field(gt=0)
    core_cell_count: int = Field(gt=0)
    shell_cell_count: int = Field(ge=0)
    interior_cell_count: int = Field(ge=0)
    layer_count: int = Field(gt=0)
    top_layer_one_based: int = Field(gt=0)
    bottom_layer_one_based: int = Field(gt=0)
    top_depth_m: float = Field(ge=0)
    bottom_depth_m: float = Field(gt=0)
    volume_m3: float = Field(gt=0)
    centroid: ConductorPosition
    label_position: ConductorPosition
    resistivity: ConductorResistivityStatistics
    touches_analysis_boundary: bool


class ConductorAnalysisResponse(BaseModel):
    model_id: str
    status: Literal["provisional_candidate_analysis"] = (
        "provisional_candidate_analysis"
    )
    mask_status: Literal["core_region_only"] = "core_region_only"
    analysis_depth_policy: Literal["complete_layers_not_deeper_than_200_km"] = (
        "complete_layers_not_deeper_than_200_km"
    )
    numbering_policy: Literal["west_to_east_then_north_to_south"] = (
        "west_to_east_then_north_to_south"
    )
    analysis_layer_count: int = Field(gt=0)
    analysis_bottom_depth_m: float = Field(gt=0)
    candidate_count: int = Field(ge=0)
    parameters: ConductorAnalysisParameters
    candidates: tuple[ConductorCandidate, ...]

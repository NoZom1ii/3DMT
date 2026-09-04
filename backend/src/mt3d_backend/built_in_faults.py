from __future__ import annotations

import json
import math
from dataclasses import dataclass
from functools import lru_cache
from importlib.resources import files
from typing import Any, Final

from mt3d_backend.api_models import (
    BuiltInFaultLayerResponse,
    FaultCategory,
    FaultCategoryCounts,
    FaultFeature,
    FaultFeatureProperties,
    Wgs84LineStringGeometry,
)


BUILT_IN_FAULT_DATASET: Final = "HimaTibetMap-1.0"
BUILT_IN_FAULT_QUERY_SCALE_FACTOR: Final = 4.0 / 3.0
BUILT_IN_FAULT_SELECTION_POLICY: Final = (
    "intersects_query_bbox_return_full_geometry"
)

CATEGORY_FILES: Final[dict[FaultCategory, str]] = {
    "normal": "normal_faults.geojson",
    "sinistral": "sinistral_faults.geojson",
    "dextral": "dextral_faults.geojson",
}
CATEGORY_LABELS: Final[dict[FaultCategory, str]] = {
    "normal": "正断层",
    "sinistral": "左旋走滑断层",
    "dextral": "右旋走滑断层",
}


class BuiltInFaultDataError(RuntimeError):
    """The packaged built-in fault snapshot is missing or malformed."""


@dataclass(frozen=True, slots=True)
class BuiltInFaultRecord:
    id: str
    category: FaultCategory
    coordinates: tuple[tuple[float, float], ...]
    name: str | None
    source: str | None
    original_type: str | None
    original_ltype: str | None


def _optional_text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _read_category(
    category: FaultCategory,
    filename: str,
) -> tuple[BuiltInFaultRecord, ...]:
    resource = files("mt3d_backend").joinpath("resources", "faults", filename)
    try:
        with resource.open("r", encoding="utf-8") as input_file:
            payload = json.load(input_file)
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise BuiltInFaultDataError(f"无法读取内置断层资源 {filename}：{error}") from error

    if not isinstance(payload, dict) or payload.get("type") != "FeatureCollection":
        raise BuiltInFaultDataError(f"{filename} 不是 GeoJSON FeatureCollection。")
    raw_features = payload.get("features")
    if not isinstance(raw_features, list):
        raise BuiltInFaultDataError(f"{filename} 缺少 features 数组。")

    records: list[BuiltInFaultRecord] = []
    for index, raw_feature in enumerate(raw_features, start=1):
        if not isinstance(raw_feature, dict):
            raise BuiltInFaultDataError(f"{filename} 第 {index} 个要素不是对象。")
        geometry = raw_feature.get("geometry")
        if not isinstance(geometry, dict) or geometry.get("type") != "LineString":
            raise BuiltInFaultDataError(
                f"{filename} 第 {index} 个要素不是 LineString。"
            )
        raw_coordinates = geometry.get("coordinates")
        if not isinstance(raw_coordinates, list) or len(raw_coordinates) < 2:
            raise BuiltInFaultDataError(
                f"{filename} 第 {index} 个要素不足两个坐标点。"
            )

        coordinates: list[tuple[float, float]] = []
        for coordinate_index, raw_coordinate in enumerate(raw_coordinates, start=1):
            if not isinstance(raw_coordinate, list) or len(raw_coordinate) < 2:
                raise BuiltInFaultDataError(
                    f"{filename} 第 {index} 个要素的第 {coordinate_index} 个坐标无效。"
                )
            try:
                longitude = float(raw_coordinate[0])
                latitude = float(raw_coordinate[1])
            except (TypeError, ValueError) as error:
                raise BuiltInFaultDataError(
                    f"{filename} 第 {index} 个要素含非数值坐标。"
                ) from error
            if not math.isfinite(longitude) or not math.isfinite(latitude):
                raise BuiltInFaultDataError(
                    f"{filename} 第 {index} 个要素含非有限坐标。"
                )
            if not -180.0 <= longitude <= 180.0 or not -90.0 <= latitude <= 90.0:
                raise BuiltInFaultDataError(
                    f"{filename} 第 {index} 个要素超出 WGS84 经纬度范围。"
                )
            coordinates.append((longitude, latitude))

        raw_properties = raw_feature.get("properties")
        properties = raw_properties if isinstance(raw_properties, dict) else {}
        source_id = raw_feature.get("id", index)
        records.append(
            BuiltInFaultRecord(
                id=f"builtin-{category}-{source_id}",
                category=category,
                coordinates=tuple(coordinates),
                name=_optional_text(properties.get("Name")),
                source=_optional_text(properties.get("Source")),
                original_type=_optional_text(properties.get("Type")),
                original_ltype=_optional_text(properties.get("ltype")),
            )
        )
    return tuple(records)


@lru_cache(maxsize=1)
def load_builtin_fault_records() -> tuple[BuiltInFaultRecord, ...]:
    """Load and validate the immutable packaged HimaTibetMap snapshot once."""

    records: list[BuiltInFaultRecord] = []
    for category, filename in CATEGORY_FILES.items():
        records.extend(_read_category(category, filename))
    return tuple(records)


def expand_bbox(
    bbox: tuple[float, float, float, float],
    scale_factor: float = BUILT_IN_FAULT_QUERY_SCALE_FACTOR,
) -> tuple[float, float, float, float]:
    """Expand a WGS84 bounding box about its centre without changing its shape."""

    minimum_longitude, minimum_latitude, maximum_longitude, maximum_latitude = bbox
    if minimum_longitude > maximum_longitude or minimum_latitude > maximum_latitude:
        raise ValueError("包围框最小值不能大于最大值。")
    if not math.isfinite(scale_factor) or scale_factor < 1.0:
        raise ValueError("包围框放大倍数必须是不小于 1 的有限数。")

    centre_longitude = (minimum_longitude + maximum_longitude) / 2.0
    centre_latitude = (minimum_latitude + maximum_latitude) / 2.0
    half_width = (maximum_longitude - minimum_longitude) * scale_factor / 2.0
    half_height = (maximum_latitude - minimum_latitude) * scale_factor / 2.0
    return (
        centre_longitude - half_width,
        centre_latitude - half_height,
        centre_longitude + half_width,
        centre_latitude + half_height,
    )


def _segment_intersects_bbox(
    start: tuple[float, float],
    end: tuple[float, float],
    bbox: tuple[float, float, float, float],
) -> bool:
    """Liang-Barsky segment/axis-aligned rectangle intersection."""

    minimum_longitude, minimum_latitude, maximum_longitude, maximum_latitude = bbox
    start_longitude, start_latitude = start
    delta_longitude = end[0] - start_longitude
    delta_latitude = end[1] - start_latitude
    lower = 0.0
    upper = 1.0

    for direction, distance in (
        (-delta_longitude, start_longitude - minimum_longitude),
        (delta_longitude, maximum_longitude - start_longitude),
        (-delta_latitude, start_latitude - minimum_latitude),
        (delta_latitude, maximum_latitude - start_latitude),
    ):
        if direction == 0.0:
            if distance < 0.0:
                return False
            continue
        ratio = distance / direction
        if direction < 0.0:
            if ratio > upper:
                return False
            lower = max(lower, ratio)
        else:
            if ratio < lower:
                return False
            upper = min(upper, ratio)
    return True


def line_string_intersects_bbox(
    coordinates: tuple[tuple[float, float], ...],
    bbox: tuple[float, float, float, float],
) -> bool:
    """Return true when any part of a line intersects the query rectangle."""

    return any(
        _segment_intersects_bbox(start, end, bbox)
        for start, end in zip(coordinates, coordinates[1:])
    )


def _category_counts(
    records: tuple[BuiltInFaultRecord, ...],
) -> FaultCategoryCounts:
    return FaultCategoryCounts(
        normal=sum(record.category == "normal" for record in records),
        sinistral=sum(record.category == "sinistral" for record in records),
        dextral=sum(record.category == "dextral" for record in records),
    )


def _records_bbox(
    records: tuple[BuiltInFaultRecord, ...],
) -> tuple[float, float, float, float] | None:
    if not records:
        return None
    longitudes = [coordinate[0] for record in records for coordinate in record.coordinates]
    latitudes = [coordinate[1] for record in records for coordinate in record.coordinates]
    return min(longitudes), min(latitudes), max(longitudes), max(latitudes)


def build_builtin_fault_layer(
    model_id: str,
    core_bbox: tuple[float, float, float, float],
) -> BuiltInFaultLayerResponse:
    """Select intersecting built-in faults and preserve each complete geometry."""

    source_records = load_builtin_fault_records()
    query_bbox = expand_bbox(core_bbox)
    selected_records = tuple(
        record
        for record in source_records
        if line_string_intersects_bbox(record.coordinates, query_bbox)
    )
    features = tuple(
        FaultFeature(
            id=record.id,
            geometry=Wgs84LineStringGeometry(coordinates=record.coordinates),
            properties=FaultFeatureProperties(
                category=record.category,
                category_label=CATEGORY_LABELS[record.category],
                name=record.name,
                source=record.source,
                original_type=record.original_type,
                original_ltype=record.original_ltype,
            ),
        )
        for record in selected_records
    )
    return BuiltInFaultLayerResponse(
        model_id=model_id,
        query_scale_factor=BUILT_IN_FAULT_QUERY_SCALE_FACTOR,
        selection_policy=BUILT_IN_FAULT_SELECTION_POLICY,
        query_bbox=query_bbox,
        bbox=_records_bbox(selected_records),
        source_feature_counts=_category_counts(source_records),
        feature_counts=_category_counts(selected_records),
        feature_count=len(features),
        features=features,
    )

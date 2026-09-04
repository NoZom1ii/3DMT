from __future__ import annotations

import codecs
import math
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO, Final

import shapefile
from pyproj import CRS, Transformer
from pyproj.exceptions import CRSError, ProjError

from mt3d_backend.api_models import (
    UserFaultFeature,
    UserFaultFeatureProperties,
    UserFaultFilesSummary,
    UserFaultGeometryCounts,
    UserFaultLayerResponse,
    Wgs84LineStringGeometry,
    Wgs84MultiLineStringGeometry,
)
from mt3d_backend.built_in_faults import (
    BUILT_IN_FAULT_QUERY_SCALE_FACTOR,
    BUILT_IN_FAULT_SELECTION_POLICY,
    expand_bbox,
    line_string_intersects_bbox,
)


REQUIRED_SHAPEFILE_EXTENSIONS: Final = (".shp", ".shx", ".dbf", ".prj")
OPTIONAL_SHAPEFILE_EXTENSIONS: Final = (".cpg",)
SUPPORTED_POLYLINE_TYPES: Final = (
    shapefile.POLYLINE,
    shapefile.POLYLINEZ,
    shapefile.POLYLINEM,
)


class UserFaultLoadError(ValueError):
    """A stable, user-facing failure while importing a Shapefile group."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True, slots=True)
class UserFaultRecord:
    source_record_one_based: int
    parts: tuple[tuple[tuple[float, float], ...], ...]
    name: str

    @property
    def is_multipart(self) -> bool:
        return len(self.parts) > 1


def safe_upload_name(filename: str | None, fallback: str) -> str:
    if not filename:
        return fallback
    return Path(filename.replace("\\", "/")).name or fallback


def validate_shapefile_group_names(
    filenames: dict[str, str | None],
) -> tuple[str, dict[str, str]]:
    """Validate extensions and a shared case-insensitive dataset stem."""

    safe_names: dict[str, str] = {}
    stems: set[str] = set()
    display_stem = ""
    for extension in (*REQUIRED_SHAPEFILE_EXTENSIONS, *OPTIONAL_SHAPEFILE_EXTENSIONS):
        filename = filenames.get(extension)
        if filename is None:
            if extension in REQUIRED_SHAPEFILE_EXTENSIONS:
                raise UserFaultLoadError(
                    "missing_shapefile_component",
                    f"缺少必需的 {extension} 文件。",
                )
            continue
        safe_name = safe_upload_name(filename, f"faults{extension}")
        if Path(safe_name).suffix.casefold() != extension:
            raise UserFaultLoadError(
                "invalid_shapefile_group",
                f"文件 {safe_name} 必须作为 {extension} 组件上传。",
            )
        stem = Path(safe_name).stem
        stems.add(stem.casefold())
        display_stem = display_stem or stem
        safe_names[extension] = safe_name

    if len(stems) != 1:
        raise UserFaultLoadError(
            "invalid_shapefile_group",
            "Shapefile 文件必须具有同名主文件名，例如 GCF.shp、GCF.shx、GCF.dbf 和 GCF.prj。",
        )
    return display_stem, safe_names


def copy_nonempty_upload(stream: BinaryIO, destination: Path) -> int:
    size_bytes = 0
    with destination.open("wb") as output:
        while chunk := stream.read(1024 * 1024):
            output.write(chunk)
            size_bytes += len(chunk)
    if size_bytes == 0:
        raise UserFaultLoadError(
            "empty_shapefile_component",
            f"{destination.suffix} 文件不能为空。",
        )
    return size_bytes


def _read_encoding(cpg_path: Path | None) -> tuple[str, str]:
    if cpg_path is None:
        return "utf-8", "utf8_fallback"
    try:
        label = cpg_path.read_text(encoding="utf-8-sig").strip()
    except (OSError, UnicodeError) as error:
        raise UserFaultLoadError(
            "invalid_shapefile_encoding",
            f".cpg 编码声明无法读取：{error}",
        ) from error
    if not label:
        raise UserFaultLoadError(
            "invalid_shapefile_encoding",
            ".cpg 文件为空，无法确定属性编码。",
        )

    normalized = label.strip().replace("_", "-")
    aliases = {
        "65001": "utf-8",
        "utf8": "utf-8",
        "936": "gbk",
    }
    candidate = aliases.get(normalized.casefold(), normalized)
    if candidate.isdigit():
        candidate = f"cp{candidate}"
    try:
        canonical = codecs.lookup(candidate).name
    except LookupError as error:
        raise UserFaultLoadError(
            "invalid_shapefile_encoding",
            f".cpg 声明了当前 Python 不支持的编码：{label}。",
        ) from error
    return canonical, "cpg"


def _read_source_crs(prj_path: Path) -> tuple[CRS, str, str | None]:
    try:
        wkt = prj_path.read_text(encoding="utf-8-sig").strip()
    except (OSError, UnicodeError) as error:
        raise UserFaultLoadError(
            "invalid_shapefile_crs",
            f".prj 无法读取：{error}",
        ) from error
    if not wkt:
        raise UserFaultLoadError("invalid_shapefile_crs", ".prj 文件为空，不能猜测坐标系。")
    try:
        source_crs = CRS.from_wkt(wkt)
    except CRSError as error:
        raise UserFaultLoadError(
            "invalid_shapefile_crs",
            f".prj 不是可识别的坐标参考系：{error}",
        ) from error
    authority = source_crs.to_authority()
    authority_text = f"{authority[0]}:{authority[1]}" if authority else None
    return source_crs, source_crs.name, authority_text


def _optional_text(value: object) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _transform_part(
    raw_points: list[list[float]] | list[tuple[float, float]],
    transformer: Transformer,
    record_index: int,
    part_index: int,
) -> tuple[tuple[float, float], ...]:
    if len(raw_points) < 2:
        raise UserFaultLoadError(
            "invalid_fault_geometry",
            f"第 {record_index} 条记录的第 {part_index} 段不足两个坐标点。",
        )
    try:
        longitudes, latitudes = transformer.transform(
            [float(point[0]) for point in raw_points],
            [float(point[1]) for point in raw_points],
            errcheck=True,
        )
    except (IndexError, TypeError, ValueError, ProjError) as error:
        raise UserFaultLoadError(
            "invalid_fault_geometry",
            f"第 {record_index} 条记录的坐标无法转换到 WGS84：{error}",
        ) from error

    coordinates: list[tuple[float, float]] = []
    for longitude, latitude in zip(longitudes, latitudes, strict=True):
        longitude_value = float(longitude)
        latitude_value = float(latitude)
        if not math.isfinite(longitude_value) or not math.isfinite(latitude_value):
            raise UserFaultLoadError(
                "invalid_fault_geometry",
                f"第 {record_index} 条记录转换后含非有限坐标。",
            )
        if not -180.0 <= longitude_value <= 180.0 or not -90.0 <= latitude_value <= 90.0:
            raise UserFaultLoadError(
                "invalid_fault_geometry",
                f"第 {record_index} 条记录转换后超出 WGS84 经纬度范围。",
            )
        coordinates.append((longitude_value, latitude_value))
    return tuple(coordinates)


def _read_records(
    shp_path: Path,
    shx_path: Path,
    dbf_path: Path,
    encoding: str,
    transformer: Transformer,
    fallback_name: str,
) -> tuple[tuple[UserFaultRecord, ...], str | None]:
    reader: shapefile.Reader | None = None
    try:
        reader = shapefile.Reader(
            shp=str(shp_path),
            shx=str(shx_path),
            dbf=str(dbf_path),
            encoding=encoding,
            encodingErrors="strict",
        )
        if reader.shapeType not in SUPPORTED_POLYLINE_TYPES:
            raise UserFaultLoadError(
                "unsupported_fault_geometry",
                "第一版用户断层只接受 PolyLine、PolyLineZ 或 PolyLineM Shapefile。",
            )
        field_names = [str(field[0]) for field in reader.fields[1:]]
        name_index = next(
            (index for index, field_name in enumerate(field_names) if field_name.casefold() == "name"),
            None,
        )
        name_field = field_names[name_index] if name_index is not None else None

        records: list[UserFaultRecord] = []
        for record_index, shape_record in enumerate(reader.iterShapeRecords(), start=1):
            shape = shape_record.shape
            if shape.shapeType not in SUPPORTED_POLYLINE_TYPES:
                raise UserFaultLoadError(
                    "invalid_fault_geometry",
                    f"第 {record_index} 条记录不是有效的线几何。",
                )
            part_starts = [int(value) for value in shape.parts]
            part_stops = [*part_starts[1:], len(shape.points)]
            parts = tuple(
                _transform_part(
                    shape.points[start:stop],
                    transformer,
                    record_index,
                    part_index,
                )
                for part_index, (start, stop) in enumerate(
                    zip(part_starts, part_stops, strict=True),
                    start=1,
                )
            )
            if not parts:
                raise UserFaultLoadError(
                    "invalid_fault_geometry",
                    f"第 {record_index} 条记录没有线段。",
                )
            source_name = (
                _optional_text(shape_record.record[name_index])
                if name_index is not None
                else None
            )
            records.append(
                UserFaultRecord(
                    source_record_one_based=record_index,
                    parts=parts,
                    name=source_name or fallback_name,
                )
            )
    except UserFaultLoadError:
        raise
    except UnicodeError as error:
        raise UserFaultLoadError(
            "invalid_shapefile_encoding",
            f"属性表无法按 {encoding} 解码：{error}",
        ) from error
    except (OSError, ValueError, shapefile.ShapefileException) as error:
        raise UserFaultLoadError(
            "invalid_shapefile",
            f"Shapefile 文件组无法读取：{error}",
        ) from error
    finally:
        if reader is not None:
            reader.close()

    if not records:
        raise UserFaultLoadError("empty_fault_dataset", "Shapefile 中没有可导入的断层记录。")
    return tuple(records), name_field


def _record_intersects_bbox(
    record: UserFaultRecord,
    bbox: tuple[float, float, float, float],
) -> bool:
    return any(line_string_intersects_bbox(part, bbox) for part in record.parts)


def _records_bbox(
    records: tuple[UserFaultRecord, ...],
) -> tuple[float, float, float, float] | None:
    if not records:
        return None
    longitudes = [point[0] for record in records for part in record.parts for point in part]
    latitudes = [point[1] for record in records for part in record.parts for point in part]
    return min(longitudes), min(latitudes), max(longitudes), max(latitudes)


def _geometry_counts(records: tuple[UserFaultRecord, ...]) -> UserFaultGeometryCounts:
    return UserFaultGeometryCounts(
        line_string=sum(not record.is_multipart for record in records),
        multi_line_string=sum(record.is_multipart for record in records),
    )


def _part_count(records: tuple[UserFaultRecord, ...]) -> int:
    return sum(len(record.parts) for record in records)


def _point_count(records: tuple[UserFaultRecord, ...]) -> int:
    return sum(len(part) for record in records for part in record.parts)


def build_user_fault_layer(
    *,
    model_id: str,
    core_bbox: tuple[float, float, float, float],
    dataset_name: str,
    files_summary: UserFaultFilesSummary,
    shp_path: Path,
    shx_path: Path,
    dbf_path: Path,
    prj_path: Path,
    cpg_path: Path | None,
) -> UserFaultLayerResponse:
    """Parse, transform, select and standardize one user Shapefile group."""

    encoding, encoding_source = _read_encoding(cpg_path)
    source_crs, source_crs_name, source_crs_authority = _read_source_crs(prj_path)
    try:
        transformer = Transformer.from_crs(source_crs, CRS.from_epsg(4326), always_xy=True)
    except (CRSError, ProjError) as error:
        raise UserFaultLoadError(
            "invalid_shapefile_crs",
            f"无法建立到 WGS84 的坐标转换：{error}",
        ) from error

    source_records, name_field = _read_records(
        shp_path,
        shx_path,
        dbf_path,
        encoding,
        transformer,
        dataset_name,
    )
    query_bbox = expand_bbox(core_bbox)
    selected_records = tuple(
        record for record in source_records if _record_intersects_bbox(record, query_bbox)
    )
    features = tuple(
        UserFaultFeature(
            id=f"user-{record.source_record_one_based}",
            geometry=(
                Wgs84MultiLineStringGeometry(coordinates=record.parts)
                if record.is_multipart
                else Wgs84LineStringGeometry(coordinates=record.parts[0])
            ),
            properties=UserFaultFeatureProperties(
                name=record.name,
                source_record_one_based=record.source_record_one_based,
            ),
        )
        for record in selected_records
    )
    return UserFaultLayerResponse(
        model_id=model_id,
        source_dataset_name=dataset_name,
        source_crs_name=source_crs_name,
        source_crs_authority=source_crs_authority,
        text_encoding=encoding,
        encoding_source=encoding_source,
        name_field=name_field,
        files=files_summary,
        query_scale_factor=BUILT_IN_FAULT_QUERY_SCALE_FACTOR,
        selection_policy=BUILT_IN_FAULT_SELECTION_POLICY,
        query_bbox=query_bbox,
        bbox=_records_bbox(selected_records),
        source_feature_count=len(source_records),
        source_part_count=_part_count(source_records),
        source_point_count=_point_count(source_records),
        source_geometry_counts=_geometry_counts(source_records),
        feature_count=len(selected_records),
        part_count=_part_count(selected_records),
        point_count=_point_count(selected_records),
        geometry_counts=_geometry_counts(selected_records),
        features=features,
    )

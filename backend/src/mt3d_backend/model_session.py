from __future__ import annotations

import shutil
import tempfile
import threading
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import BinaryIO
from uuid import uuid4

import numpy as np

from mt3d_backend.api_models import (
    ApiWarning,
    CoreAxisSummary,
    CoreSummary,
    CurrentModelSummary,
    DataSummary,
    DisplayLimitSummary,
    GeoreferenceSummary,
    GridSummary,
    ModelFilesSummary,
    ModelShapeSummary,
    ResistivityRangeSummary,
    ResidualSummary,
    StationCoverageSummary,
    UserFaultFilesSummary,
    UserFaultLayerResponse,
    UploadedFileSummary,
)
from mt3d_backend.georeference import GeoreferenceError
from mt3d_backend.model_analysis import ModelAnalysisError
from mt3d_backend.pair_validation import PairValidation, validate_rho_dat
from mt3d_backend.parsers.dat import DatParseError, parse_dat
from mt3d_backend.parsers.rho import RhoParseError, parse_rho
from mt3d_backend.spatial_layers import build_surface_grid_layer
from mt3d_backend.user_faults import (
    UserFaultLoadError,
    build_user_fault_layer,
    copy_nonempty_upload,
    validate_shapefile_group_names,
)
from mt3d_backend.volume_layers import (
    DISPLAY_DEPTH_LIMIT_M,
    maximum_display_layer_one_based,
)


UPLOAD_CHUNK_SIZE = 1024 * 1024


class ModelLoadError(ValueError):
    """A user-facing failure while loading one `.rho + .dat` pair."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True, slots=True)
class UploadedFileInfo:
    name: str
    size_bytes: int


@dataclass(slots=True)
class ActiveModel:
    id: str
    loaded_at: datetime
    rho_file: UploadedFileInfo
    dat_file: UploadedFileInfo
    validation: PairValidation
    temporary_directory: Path

    def summary(self) -> CurrentModelSummary:
        validation = self.validation
        model = validation.model
        data = validation.data
        core = validation.core
        georeference = validation.georeference
        station_count = len(data.stations)
        residuals = georeference.residuals_m
        maximum_display_layer = maximum_display_layer_one_based(validation)
        display_bottom_depth_m = (
            float(model.depth_edges_m[maximum_display_layer])
            if maximum_display_layer > 0
            else 0.0
        )

        warnings: list[ApiWarning] = []
        if validation.stations_in_model < station_count:
            outside = station_count - validation.stations_in_model
            warnings.append(
                ApiWarning(
                    code="stations_outside_full_model",
                    message=f"有 {outside} 个测站位于完整模型水平范围之外，已按约定继续加载。",
                )
            )
        if validation.stations_in_core < station_count:
            outside = station_count - validation.stations_in_core
            warnings.append(
                ApiWarning(
                    code="stations_outside_core",
                    message=f"有 {outside} 个测站位于核心区之外，已按约定继续加载。",
                )
            )
        maximum_residual = float(np.max(residuals))
        if maximum_residual > 250.0:
            warnings.append(
                ApiWarning(
                    code="large_georeference_residual",
                    message=(
                        "测站定位最大残差超过 250 m；模型仍可加载，但显示时应核对坐标。"
                    ),
                )
            )
        if abs(georeference.scale - 1.0) > 0.01:
            warnings.append(
                ApiWarning(
                    code="unusual_georeference_scale",
                    message="坐标拟合尺度与 1 相差超过 1%；模型仍可加载，但应检查文件配对。",
                )
            )

        return CurrentModelSummary(
            id=self.id,
            loaded_at=self.loaded_at,
            files=ModelFilesSummary(
                rho=UploadedFileSummary(
                    name=self.rho_file.name,
                    size_bytes=self.rho_file.size_bytes,
                ),
                dat=UploadedFileSummary(
                    name=self.dat_file.name,
                    size_bytes=self.dat_file.size_bytes,
                ),
            ),
            grid=GridSummary(
                shape=ModelShapeSummary(
                    depth=model.shape[0],
                    northing=model.shape[1],
                    easting=model.shape[2],
                ),
                total_cell_count=model.cell_count,
                bottom_depth_m=float(model.depth_edges_m[-1]),
                source_rotation_deg=model.source_rotation_deg,
                resistivity=ResistivityRangeSummary(
                    minimum_ohm_m=float(np.min(model.resistivity_ohm_m)),
                    maximum_ohm_m=float(np.max(model.resistivity_ohm_m)),
                ),
                display_limit=DisplayLimitSummary(
                    depth_limit_m=DISPLAY_DEPTH_LIMIT_M,
                    maximum_layer_one_based=maximum_display_layer,
                    bottom_depth_m=display_bottom_depth_m,
                ),
            ),
            data=DataSummary(
                station_count=station_count,
                period_count=len(data.periods_s),
                record_count=data.record_count,
                components=data.components,
            ),
            core=CoreSummary(
                definition="longest central contiguous run of minimum cell width",
                northing=CoreAxisSummary(
                    first_cell_one_based=core.northing.start_index + 1,
                    last_cell_one_based=core.northing.stop_index,
                    cell_count=core.northing.cell_count,
                    cell_width_m=core.northing.cell_width_m,
                    edge_range_m=(
                        core.northing.minimum_edge_m,
                        core.northing.maximum_edge_m,
                    ),
                ),
                easting=CoreAxisSummary(
                    first_cell_one_based=core.easting.start_index + 1,
                    last_cell_one_based=core.easting.stop_index,
                    cell_count=core.easting.cell_count,
                    cell_width_m=core.easting.cell_width_m,
                    edge_range_m=(
                        core.easting.minimum_edge_m,
                        core.easting.maximum_edge_m,
                    ),
                ),
                horizontal_cell_count=core.horizontal_cell_count,
                width_northing_m=(
                    core.northing.maximum_edge_m - core.northing.minimum_edge_m
                ),
                width_easting_m=(
                    core.easting.maximum_edge_m - core.easting.minimum_edge_m
                ),
            ),
            station_coverage=StationCoverageSummary(
                total=station_count,
                in_full_model=validation.stations_in_model,
                outside_full_model=station_count - validation.stations_in_model,
                in_core=validation.stations_in_core,
                outside_core=station_count - validation.stations_in_core,
            ),
            georeference=GeoreferenceSummary(
                method="WGS84 to inferred UTM plus 2D similarity fit",
                utm_epsg=georeference.utm_epsg,
                scale=georeference.scale,
                rotation_deg=georeference.rotation_deg,
                translation_easting_m=georeference.translation_easting_m,
                translation_northing_m=georeference.translation_northing_m,
                residual=ResidualSummary(
                    mean_m=float(np.mean(residuals)),
                    median_m=float(np.median(residuals)),
                    p95_m=float(np.percentile(residuals, 95)),
                    maximum_m=maximum_residual,
                ),
            ),
            warnings=tuple(warnings),
        )


@dataclass(frozen=True, slots=True)
class ModelSpatialSnapshot:
    model_id: str
    validation: PairValidation


def _safe_display_name(filename: str | None, fallback: str) -> str:
    if not filename:
        return fallback
    return Path(filename.replace("\\", "/")).name or fallback


def _copy_upload(stream: BinaryIO, destination: Path) -> int:
    size_bytes = 0
    with destination.open("wb") as output:
        while chunk := stream.read(UPLOAD_CHUNK_SIZE):
            output.write(chunk)
            size_bytes += len(chunk)
    if size_bytes == 0:
        raise ModelLoadError("empty_upload", "上传文件不能为空。")
    return size_bytes


def _cleanup_directory(path: Path) -> None:
    shutil.rmtree(path, ignore_errors=True)


class ModelSession:
    """Own the one active in-memory model for this local backend process."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._active: ActiveModel | None = None
        self._user_fault_layer: UserFaultLayerResponse | None = None

    @property
    def has_active_model(self) -> bool:
        with self._lock:
            return self._active is not None

    def current(self) -> CurrentModelSummary | None:
        with self._lock:
            return self._active.summary() if self._active else None

    def spatial_snapshot(self) -> ModelSpatialSnapshot | None:
        with self._lock:
            if not self._active:
                return None
            return ModelSpatialSnapshot(
                model_id=self._active.id,
                validation=self._active.validation,
            )

    def current_user_faults(
        self,
    ) -> tuple[str, UserFaultLayerResponse | None] | None:
        with self._lock:
            if not self._active:
                return None
            return self._active.id, self._user_fault_layer

    def load(
        self,
        rho_stream: BinaryIO,
        rho_filename: str | None,
        dat_stream: BinaryIO,
        dat_filename: str | None,
    ) -> CurrentModelSummary:
        with self._lock:
            temporary_directory = Path(tempfile.mkdtemp(prefix="mt3d-model-"))
            rho_path = temporary_directory / "model.rho"
            dat_path = temporary_directory / "stations.dat"
            try:
                rho_size = _copy_upload(rho_stream, rho_path)
                dat_size = _copy_upload(dat_stream, dat_path)
            except (ModelLoadError, OSError) as error:
                _cleanup_directory(temporary_directory)
                if isinstance(error, ModelLoadError):
                    raise
                raise ModelLoadError("upload_io_error", f"保存上传文件失败：{error}") from error

            try:
                model = parse_rho(rho_path)
            except (RhoParseError, UnicodeError, OSError) as error:
                _cleanup_directory(temporary_directory)
                raise ModelLoadError("invalid_rho", f".rho 解析失败：{error}") from error

            try:
                data = parse_dat(dat_path)
            except (DatParseError, UnicodeError, OSError) as error:
                _cleanup_directory(temporary_directory)
                raise ModelLoadError("invalid_dat", f".dat 解析失败：{error}") from error

            try:
                validation = validate_rho_dat(model, data)
            except (GeoreferenceError, ModelAnalysisError) as error:
                _cleanup_directory(temporary_directory)
                raise ModelLoadError("invalid_model_pair", f"联合校验失败：{error}") from error

            next_active = ActiveModel(
                id=str(uuid4()),
                loaded_at=datetime.now(UTC),
                rho_file=UploadedFileInfo(
                    name=_safe_display_name(rho_filename, "model.rho"),
                    size_bytes=rho_size,
                ),
                dat_file=UploadedFileInfo(
                    name=_safe_display_name(dat_filename, "stations.dat"),
                    size_bytes=dat_size,
                ),
                validation=validation,
                temporary_directory=temporary_directory,
            )
            next_summary = next_active.summary()
            previous = self._active
            self._active = next_active
            self._user_fault_layer = None
            if previous:
                _cleanup_directory(previous.temporary_directory)
            return next_summary

    def load_user_faults(
        self,
        *,
        shp_stream: BinaryIO,
        shp_filename: str | None,
        shx_stream: BinaryIO,
        shx_filename: str | None,
        dbf_stream: BinaryIO,
        dbf_filename: str | None,
        prj_stream: BinaryIO,
        prj_filename: str | None,
        cpg_stream: BinaryIO | None,
        cpg_filename: str | None,
    ) -> UserFaultLayerResponse:
        """Transactionally replace the user fault layer for the active model."""

        with self._lock:
            if not self._active:
                raise UserFaultLoadError(
                    "no_current_model",
                    "当前没有已加载模型，请先上传 .rho + .dat。",
                )
            dataset_name, safe_names = validate_shapefile_group_names(
                {
                    ".shp": shp_filename,
                    ".shx": shx_filename,
                    ".dbf": dbf_filename,
                    ".prj": prj_filename,
                    ".cpg": cpg_filename if cpg_stream is not None else None,
                }
            )
            temporary_directory = Path(tempfile.mkdtemp(prefix="mt3d-user-fault-"))
            paths = {
                extension: temporary_directory / f"dataset{extension}"
                for extension in safe_names
            }
            streams: dict[str, BinaryIO] = {
                ".shp": shp_stream,
                ".shx": shx_stream,
                ".dbf": dbf_stream,
                ".prj": prj_stream,
            }
            if cpg_stream is not None:
                streams[".cpg"] = cpg_stream

            try:
                sizes = {
                    extension: copy_nonempty_upload(stream, paths[extension])
                    for extension, stream in streams.items()
                }
                files_summary = UserFaultFilesSummary(
                    shp=UploadedFileSummary(
                        name=safe_names[".shp"], size_bytes=sizes[".shp"]
                    ),
                    shx=UploadedFileSummary(
                        name=safe_names[".shx"], size_bytes=sizes[".shx"]
                    ),
                    dbf=UploadedFileSummary(
                        name=safe_names[".dbf"], size_bytes=sizes[".dbf"]
                    ),
                    prj=UploadedFileSummary(
                        name=safe_names[".prj"], size_bytes=sizes[".prj"]
                    ),
                    cpg=(
                        UploadedFileSummary(
                            name=safe_names[".cpg"], size_bytes=sizes[".cpg"]
                        )
                        if ".cpg" in safe_names
                        else None
                    ),
                )
                core_bbox = build_surface_grid_layer(
                    self._active.id,
                    self._active.validation,
                ).bbox
                next_layer = build_user_fault_layer(
                    model_id=self._active.id,
                    core_bbox=core_bbox,
                    dataset_name=dataset_name,
                    files_summary=files_summary,
                    shp_path=paths[".shp"],
                    shx_path=paths[".shx"],
                    dbf_path=paths[".dbf"],
                    prj_path=paths[".prj"],
                    cpg_path=paths.get(".cpg"),
                )
            except UserFaultLoadError:
                raise
            except OSError as error:
                raise UserFaultLoadError(
                    "upload_io_error",
                    f"保存 Shapefile 文件组失败：{error}",
                ) from error
            finally:
                _cleanup_directory(temporary_directory)
            self._user_fault_layer = next_layer
            return next_layer

    def clear_user_faults(self) -> tuple[str, bool] | None:
        with self._lock:
            if not self._active:
                return None
            had_user_faults = self._user_fault_layer is not None
            self._user_fault_layer = None
            return self._active.id, had_user_faults

    def clear(self) -> bool:
        with self._lock:
            previous = self._active
            self._active = None
            self._user_fault_layer = None
            if previous:
                _cleanup_directory(previous.temporary_directory)
                return True
            return False

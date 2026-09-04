from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Annotated, AsyncIterator

from fastapi import FastAPI, File, HTTPException, Query, Request, UploadFile, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from mt3d_backend.api_models import (
    ApiErrorResponse,
    BuiltInFaultLayerResponse,
    ClearModelResponse,
    ClearUserFaultResponse,
    ConductorAnalysisResponse,
    CurrentModelResponse,
    HealthResponse,
    LoadModelResponse,
    ResistivityVolumeResponse,
    StationLayerResponse,
    SurfaceGridLayerResponse,
    UserFaultStateResponse,
)
from mt3d_backend.built_in_faults import build_builtin_fault_layer
from mt3d_backend.conductor_analysis import build_conductor_analysis
from mt3d_backend.model_session import ModelLoadError, ModelSession, ModelSpatialSnapshot
from mt3d_backend.spatial_layers import build_station_layer, build_surface_grid_layer
from mt3d_backend.user_faults import UserFaultLoadError
from mt3d_backend.volume_layers import (
    DISPLAY_DEPTH_LIMIT_M,
    build_resistivity_volume,
    maximum_display_layer_one_based,
)


def create_app(model_session: ModelSession | None = None) -> FastAPI:
    session = model_session or ModelSession()

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        session.clear()

    app = FastAPI(
        title="MT 3D GIS Local API",
        version="0.8.0",
        description=(
            "本机 `.rho + .dat` 加载与当前模型会话。原始文件格式只由后端解释。"
        ),
        lifespan=lifespan,
    )
    app.state.model_session = session

    def require_spatial_snapshot() -> ModelSpatialSnapshot:
        snapshot = session.spatial_snapshot()
        if snapshot is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={
                    "code": "no_current_model",
                    "message": "当前没有已加载模型，请先上传 .rho + .dat。",
                },
            )
        return snapshot

    @app.exception_handler(RequestValidationError)
    async def request_validation_error(
        _: Request,
        __: RequestValidationError,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content={
                "detail": {
                    "code": "invalid_request",
                    "message": "请求参数不合法，请检查上传字段或数值范围。",
                }
            },
        )

    @app.get("/api/health", response_model=HealthResponse, tags=["system"])
    def health() -> HealthResponse:
        return HealthResponse(
            status="ok",
            service="mt3d-backend",
            active_model=session.has_active_model,
        )

    @app.post(
        "/api/models/load",
        response_model=LoadModelResponse,
        responses={422: {"model": ApiErrorResponse}},
        tags=["models"],
    )
    def load_model(
        rho_file: Annotated[UploadFile, File(description="权威 ModEM .rho 模型")],
        dat_file: Annotated[UploadFile, File(description="同模型 ModEM .dat 数据")],
    ) -> LoadModelResponse:
        try:
            model = session.load(
                rho_stream=rho_file.file,
                rho_filename=rho_file.filename,
                dat_stream=dat_file.file,
                dat_filename=dat_file.filename,
            )
        except ModelLoadError as error:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail={"code": error.code, "message": error.message},
            ) from error
        return LoadModelResponse(status="loaded", model=model)

    @app.get(
        "/api/models/current",
        response_model=CurrentModelResponse,
        tags=["models"],
    )
    def current_model() -> CurrentModelResponse:
        model = session.current()
        return CurrentModelResponse(
            status="loaded" if model else "empty",
            model=model,
        )

    @app.get(
        "/api/models/current/stations",
        response_model=StationLayerResponse,
        responses={404: {"model": ApiErrorResponse}},
        tags=["spatial layers"],
    )
    def current_stations() -> StationLayerResponse:
        snapshot = require_spatial_snapshot()
        return build_station_layer(snapshot.model_id, snapshot.validation)

    @app.get(
        "/api/models/current/surface-grid",
        response_model=SurfaceGridLayerResponse,
        responses={404: {"model": ApiErrorResponse}},
        tags=["spatial layers"],
    )
    def current_surface_grid() -> SurfaceGridLayerResponse:
        snapshot = require_spatial_snapshot()
        return build_surface_grid_layer(snapshot.model_id, snapshot.validation)

    @app.get(
        "/api/models/current/faults/builtin",
        response_model=BuiltInFaultLayerResponse,
        responses={404: {"model": ApiErrorResponse}},
        tags=["spatial layers"],
    )
    def current_builtin_faults() -> BuiltInFaultLayerResponse:
        snapshot = require_spatial_snapshot()
        core_bbox = build_surface_grid_layer(
            snapshot.model_id,
            snapshot.validation,
        ).bbox
        return build_builtin_fault_layer(snapshot.model_id, core_bbox)

    @app.get(
        "/api/models/current/faults/user",
        response_model=UserFaultStateResponse,
        responses={404: {"model": ApiErrorResponse}},
        tags=["spatial layers"],
    )
    def current_user_faults() -> UserFaultStateResponse:
        state = session.current_user_faults()
        if state is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={
                    "code": "no_current_model",
                    "message": "当前没有已加载模型，请先上传 .rho + .dat。",
                },
            )
        model_id, layer = state
        return UserFaultStateResponse(
            status="loaded" if layer else "empty",
            model_id=model_id,
            layer=layer,
        )

    @app.post(
        "/api/models/current/faults/user",
        response_model=UserFaultStateResponse,
        responses={
            404: {"model": ApiErrorResponse},
            422: {"model": ApiErrorResponse},
        },
        tags=["spatial layers"],
    )
    def load_user_faults(
        shp_file: Annotated[UploadFile | None, File(description="Shapefile .shp 主文件")] = None,
        shx_file: Annotated[UploadFile | None, File(description="Shapefile .shx 索引")] = None,
        dbf_file: Annotated[UploadFile | None, File(description="Shapefile .dbf 属性表")] = None,
        prj_file: Annotated[UploadFile | None, File(description="Shapefile .prj 坐标系")] = None,
        cpg_file: Annotated[UploadFile | None, File(description="可选 .cpg 属性编码")] = None,
    ) -> UserFaultStateResponse:
        required = {
            ".shp": shp_file,
            ".shx": shx_file,
            ".dbf": dbf_file,
            ".prj": prj_file,
        }
        missing = [extension for extension, upload in required.items() if upload is None]
        if missing:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail={
                    "code": "missing_shapefile_component",
                    "message": f"缺少必需的 Shapefile 文件：{', '.join(missing)}。",
                },
            )
        assert shp_file is not None
        assert shx_file is not None
        assert dbf_file is not None
        assert prj_file is not None
        try:
            layer = session.load_user_faults(
                shp_stream=shp_file.file,
                shp_filename=shp_file.filename,
                shx_stream=shx_file.file,
                shx_filename=shx_file.filename,
                dbf_stream=dbf_file.file,
                dbf_filename=dbf_file.filename,
                prj_stream=prj_file.file,
                prj_filename=prj_file.filename,
                cpg_stream=cpg_file.file if cpg_file else None,
                cpg_filename=cpg_file.filename if cpg_file else None,
            )
        except UserFaultLoadError as error:
            response_status = (
                status.HTTP_404_NOT_FOUND
                if error.code == "no_current_model"
                else status.HTTP_422_UNPROCESSABLE_CONTENT
            )
            raise HTTPException(
                status_code=response_status,
                detail={"code": error.code, "message": error.message},
            ) from error
        return UserFaultStateResponse(status="loaded", model_id=layer.model_id, layer=layer)

    @app.delete(
        "/api/models/current/faults/user",
        response_model=ClearUserFaultResponse,
        responses={404: {"model": ApiErrorResponse}},
        tags=["spatial layers"],
    )
    def clear_user_faults() -> ClearUserFaultResponse:
        result = session.clear_user_faults()
        if result is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={
                    "code": "no_current_model",
                    "message": "当前没有已加载模型，请先上传 .rho + .dat。",
                },
            )
        model_id, had_user_faults = result
        return ClearUserFaultResponse(
            model_id=model_id,
            had_user_faults=had_user_faults,
        )

    @app.get(
        "/api/models/current/resistivity-volume",
        response_model=ResistivityVolumeResponse,
        responses={
            404: {"model": ApiErrorResponse},
            422: {"model": ApiErrorResponse},
        },
        tags=["spatial layers"],
    )
    def current_resistivity_volume(
        maximum_layer: Annotated[int, Query(ge=1)] = 10,
    ) -> ResistivityVolumeResponse:
        snapshot = require_spatial_snapshot()
        maximum_display_layer = maximum_display_layer_one_based(snapshot.validation)
        if maximum_layer > maximum_display_layer:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail={
                    "code": "invalid_layer_range",
                    "message": (
                        f"显示层号必须位于 1～{maximum_display_layer}；"
                        f"只显示底部深度不超过 {DISPLAY_DEPTH_LIMIT_M / 1000:.0f} km 的完整层。"
                    ),
                },
            )
        return build_resistivity_volume(
            snapshot.model_id,
            snapshot.validation,
            maximum_layer,
        )

    @app.get(
        "/api/models/current/conductors",
        response_model=ConductorAnalysisResponse,
        responses={404: {"model": ApiErrorResponse}},
        tags=["spatial layers"],
    )
    def current_conductors() -> ConductorAnalysisResponse:
        snapshot = require_spatial_snapshot()
        return build_conductor_analysis(snapshot.model_id, snapshot.validation)

    @app.delete(
        "/api/models/current",
        response_model=ClearModelResponse,
        tags=["models"],
    )
    def clear_model() -> ClearModelResponse:
        return ClearModelResponse(status="cleared", had_model=session.clear())

    return app


app = create_app()

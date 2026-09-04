from __future__ import annotations

import numpy as np

from mt3d_backend.api_models import (
    StationFeature,
    StationFeatureProperties,
    StationLayerResponse,
    SurfaceGridCellCounts,
    SurfaceGridLayerResponse,
    SurfaceGridLineFeature,
    SurfaceGridLineProperties,
    Wgs84LineStringGeometry,
    Wgs84PointGeometry,
)
from mt3d_backend.pair_validation import PairValidation


def build_station_layer(
    model_id: str,
    validation: PairValidation,
) -> StationLayerResponse:
    features: list[StationFeature] = []
    longitudes: list[float] = []
    latitudes: list[float] = []
    for index, (station, residual) in enumerate(
        zip(
            validation.data.stations,
            validation.georeference.residuals_m,
            strict=True,
        )
    ):
        longitude = float(station.longitude_deg)
        latitude = float(station.latitude_deg)
        longitudes.append(longitude)
        latitudes.append(latitude)
        features.append(
            StationFeature(
                id=f"station-{index + 1}",
                geometry=Wgs84PointGeometry(
                    coordinates=(longitude, latitude),
                ),
                properties=StationFeatureProperties(
                    name=station.name,
                    local_northing_m=station.local_northing_m,
                    local_easting_m=station.local_easting_m,
                    source_local_z_m=station.local_z_m,
                    georeference_residual_m=float(residual),
                ),
            )
        )

    return StationLayerResponse(
        model_id=model_id,
        feature_count=len(features),
        bbox=(
            min(longitudes),
            min(latitudes),
            max(longitudes),
            max(latitudes),
        ),
        features=tuple(features),
    )


def build_surface_grid_layer(
    model_id: str,
    validation: PairValidation,
) -> SurfaceGridLayerResponse:
    model = validation.model
    core = validation.core
    northing_edges = model.northing_edges_m[
        core.northing.start_index : core.northing.stop_index + 1
    ]
    easting_edges = model.easting_edges_m[
        core.easting.start_index : core.easting.stop_index + 1
    ]
    local_northing, local_easting = np.meshgrid(
        northing_edges,
        easting_edges,
        indexing="ij",
    )
    longitude, latitude = validation.georeference.local_to_wgs84(
        local_northing.ravel(),
        local_easting.ravel(),
    )
    longitude = longitude.reshape(local_northing.shape)
    latitude = latitude.reshape(local_northing.shape)

    features: list[SurfaceGridLineFeature] = []
    last_northing_edge = northing_edges.size - 1
    last_easting_edge = easting_edges.size - 1
    for index in range(northing_edges.size):
        coordinates = tuple(
            (float(lon), float(lat))
            for lon, lat in zip(longitude[index, :], latitude[index, :], strict=True)
        )
        features.append(
            SurfaceGridLineFeature(
                id=f"surface-grid-northing-{index}",
                geometry=Wgs84LineStringGeometry(coordinates=coordinates),
                properties=SurfaceGridLineProperties(
                    edge_axis="northing",
                    edge_index_zero_based=index,
                    outer_boundary=index in (0, last_northing_edge),
                ),
            )
        )
    for index in range(easting_edges.size):
        coordinates = tuple(
            (float(lon), float(lat))
            for lon, lat in zip(longitude[:, index], latitude[:, index], strict=True)
        )
        features.append(
            SurfaceGridLineFeature(
                id=f"surface-grid-easting-{index}",
                geometry=Wgs84LineStringGeometry(coordinates=coordinates),
                properties=SurfaceGridLineProperties(
                    edge_axis="easting",
                    edge_index_zero_based=index,
                    outer_boundary=index in (0, last_easting_edge),
                ),
            )
        )

    return SurfaceGridLayerResponse(
        model_id=model_id,
        cell_counts=SurfaceGridCellCounts(
            northing=core.northing.cell_count,
            easting=core.easting.cell_count,
            total=core.horizontal_cell_count,
        ),
        line_count=len(features),
        bbox=(
            float(np.min(longitude)),
            float(np.min(latitude)),
            float(np.max(longitude)),
            float(np.max(latitude)),
        ),
        features=tuple(features),
    )

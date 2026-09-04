from __future__ import annotations

import numpy as np

from mt3d_backend.api_models import (
    ResistivityVolumeGrid,
    ResistivityVolumeLayer,
    ResistivityVolumeResponse,
    ResistivityVolumeStatistics,
)
from mt3d_backend.pair_validation import PairValidation


DISPLAY_DEPTH_LIMIT_M = 200_000.0


def maximum_display_layer_one_based(validation: PairValidation) -> int:
    layer_bottoms = validation.model.depth_edges_m[1:]
    eligible = np.flatnonzero(layer_bottoms <= DISPLAY_DEPTH_LIMIT_M)
    return int(eligible[-1] + 1) if eligible.size else 0


def build_resistivity_volume(
    model_id: str,
    validation: PairValidation,
    maximum_layer_one_based: int,
) -> ResistivityVolumeResponse:
    model = validation.model
    core = validation.core
    maximum_display_layer = maximum_display_layer_one_based(validation)
    if (
        maximum_layer_one_based < 1
        or maximum_layer_one_based > maximum_display_layer
    ):
        raise ValueError(
            f"maximum layer must be between 1 and {maximum_display_layer}, "
            f"got {maximum_layer_one_based}"
        )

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

    values = model.resistivity_ohm_m[
        :maximum_layer_one_based,
        core.northing.start_index : core.northing.stop_index,
        core.easting.start_index : core.easting.stop_index,
    ]
    horizontal_cell_count = core.horizontal_cell_count
    layers = tuple(
        ResistivityVolumeLayer(
            layer_one_based=index + 1,
            top_depth_m=float(model.depth_edges_m[index]),
            bottom_depth_m=float(model.depth_edges_m[index + 1]),
            thickness_m=float(model.depth_thicknesses_m[index]),
            cell_count=horizontal_cell_count,
            resistivity_ohm_m=tuple(float(value) for value in layer.ravel()),
        )
        for index, layer in enumerate(values)
    )

    return ResistivityVolumeResponse(
        model_id=model_id,
        maximum_layer_one_based=maximum_layer_one_based,
        total_cell_count=int(values.size),
        grid=ResistivityVolumeGrid(
            node_shape=(northing_edges.size, easting_edges.size),
            cell_shape=(
                core.northing.cell_count,
                core.easting.cell_count,
            ),
            northing_cell_width_m=core.northing.cell_width_m,
            easting_cell_width_m=core.easting.cell_width_m,
            node_longitude_deg=tuple(float(value) for value in longitude),
            node_latitude_deg=tuple(float(value) for value in latitude),
        ),
        layers=layers,
        statistics=ResistivityVolumeStatistics(
            minimum_ohm_m=float(np.min(values)),
            maximum_ohm_m=float(np.max(values)),
        ),
    )

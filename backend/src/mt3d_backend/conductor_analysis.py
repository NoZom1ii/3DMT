from __future__ import annotations

from collections import deque
from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

from mt3d_backend.api_models import (
    ConductorAnalysisParameters,
    ConductorAnalysisResponse,
    ConductorCandidate,
    ConductorPosition,
    ConductorResistivityStatistics,
)
from mt3d_backend.pair_validation import PairValidation
from mt3d_backend.volume_layers import maximum_display_layer_one_based


DEFAULT_CORE_THRESHOLD_OHM_M = 10.0
DEFAULT_ENVELOPE_THRESHOLD_OHM_M = 30.0
DEFAULT_MINIMUM_CELL_COUNT = 300
DEFAULT_MINIMUM_CORE_CELL_COUNT = 20
DEFAULT_MINIMUM_LAYER_COUNT = 5
DEFAULT_MINIMUM_VOLUME_M3 = 100_000_000_000.0


@dataclass(frozen=True, slots=True)
class _ComponentMetrics:
    flat_indices: npt.NDArray[np.int64]
    core_cell_count: int
    shell_cell_count: int
    volume_m3: float
    centroid_northing_m: float
    centroid_easting_m: float
    centroid_depth_m: float
    label_northing_m: float
    label_easting_m: float
    label_depth_m: float
    top_layer_one_based: int
    bottom_layer_one_based: int
    top_depth_m: float
    bottom_depth_m: float
    minimum_resistivity_ohm_m: float
    maximum_resistivity_ohm_m: float
    mean_resistivity_ohm_m: float
    touches_analysis_boundary: bool

    @property
    def cell_count(self) -> int:
        return int(self.flat_indices.size)


def _component_indices(
    mask: npt.NDArray[np.bool_],
) -> list[npt.NDArray[np.int64]]:
    depth_count, northing_count, easting_count = mask.shape
    layer_size = northing_count * easting_count
    visited = np.zeros(mask.size, dtype=np.bool_)
    flat_mask = mask.ravel()
    components: list[npt.NDArray[np.int64]] = []

    for seed_value in np.flatnonzero(flat_mask):
        seed = int(seed_value)
        if visited[seed]:
            continue
        visited[seed] = True
        queue: deque[int] = deque((seed,))
        members: list[int] = []
        while queue:
            current = queue.popleft()
            members.append(current)
            depth_index, horizontal_index = divmod(current, layer_size)
            northing_index, easting_index = divmod(horizontal_index, easting_count)
            neighbours: list[int] = []
            if depth_index > 0:
                neighbours.append(current - layer_size)
            if depth_index + 1 < depth_count:
                neighbours.append(current + layer_size)
            if northing_index > 0:
                neighbours.append(current - easting_count)
            if northing_index + 1 < northing_count:
                neighbours.append(current + easting_count)
            if easting_index > 0:
                neighbours.append(current - 1)
            if easting_index + 1 < easting_count:
                neighbours.append(current + 1)
            for neighbour in neighbours:
                if flat_mask[neighbour] and not visited[neighbour]:
                    visited[neighbour] = True
                    queue.append(neighbour)
        components.append(np.asarray(members, dtype=np.int64))
    return components


def _shell_cell_count(
    component: npt.NDArray[np.int64],
    component_mask: npt.NDArray[np.bool_],
) -> tuple[int, bool]:
    depth_count, northing_count, easting_count = component_mask.shape
    layer_size = northing_count * easting_count
    flat_mask = component_mask.ravel()
    shell_count = 0
    touches_boundary = False
    for current_value in component:
        current = int(current_value)
        depth_index, horizontal_index = divmod(current, layer_size)
        northing_index, easting_index = divmod(horizontal_index, easting_count)
        boundary = (
            depth_index == 0
            or depth_index + 1 == depth_count
            or northing_index == 0
            or northing_index + 1 == northing_count
            or easting_index == 0
            or easting_index + 1 == easting_count
        )
        touches_boundary = touches_boundary or boundary
        if boundary:
            shell_count += 1
            continue
        neighbours = (
            current - layer_size,
            current + layer_size,
            current - easting_count,
            current + easting_count,
            current - 1,
            current + 1,
        )
        if any(not flat_mask[neighbour] for neighbour in neighbours):
            shell_count += 1
    return shell_count, touches_boundary


def _metrics_for_component(
    component: npt.NDArray[np.int64],
    values: npt.NDArray[np.float64],
    northing_centres_m: npt.NDArray[np.float64],
    easting_centres_m: npt.NDArray[np.float64],
    depth_centres_m: npt.NDArray[np.float64],
    northing_widths_m: npt.NDArray[np.float64],
    easting_widths_m: npt.NDArray[np.float64],
    depth_thicknesses_m: npt.NDArray[np.float64],
    envelope_mask: npt.NDArray[np.bool_],
    core_threshold_ohm_m: float,
) -> _ComponentMetrics:
    depth_count, northing_count, easting_count = values.shape
    layer_size = northing_count * easting_count
    depth_indices = component // layer_size
    horizontal_indices = component % layer_size
    northing_indices = horizontal_indices // easting_count
    easting_indices = horizontal_indices % easting_count
    component_values = values.ravel()[component]
    cell_volumes = (
        depth_thicknesses_m[depth_indices]
        * northing_widths_m[northing_indices]
        * easting_widths_m[easting_indices]
    )
    total_volume = float(np.sum(cell_volumes))
    centroid_northing = float(
        np.average(northing_centres_m[northing_indices], weights=cell_volumes)
    )
    centroid_easting = float(
        np.average(easting_centres_m[easting_indices], weights=cell_volumes)
    )
    centroid_depth = float(
        np.average(depth_centres_m[depth_indices], weights=cell_volumes)
    )
    top_layer_index = int(np.min(depth_indices))
    bottom_layer_index = int(np.max(depth_indices))
    label_members = depth_indices == top_layer_index
    label_weights = cell_volumes[label_members]
    label_northing = float(
        np.average(northing_centres_m[northing_indices[label_members]], weights=label_weights)
    )
    label_easting = float(
        np.average(easting_centres_m[easting_indices[label_members]], weights=label_weights)
    )
    shell_count, touches_boundary = _shell_cell_count(component, envelope_mask)
    return _ComponentMetrics(
        flat_indices=component,
        core_cell_count=int(np.count_nonzero(component_values <= core_threshold_ohm_m)),
        shell_cell_count=shell_count,
        volume_m3=total_volume,
        centroid_northing_m=centroid_northing,
        centroid_easting_m=centroid_easting,
        centroid_depth_m=centroid_depth,
        label_northing_m=label_northing,
        label_easting_m=label_easting,
        label_depth_m=float(depth_centres_m[top_layer_index]),
        top_layer_one_based=top_layer_index + 1,
        bottom_layer_one_based=bottom_layer_index + 1,
        top_depth_m=float(depth_centres_m[top_layer_index] - depth_thicknesses_m[top_layer_index] / 2),
        bottom_depth_m=float(depth_centres_m[bottom_layer_index] + depth_thicknesses_m[bottom_layer_index] / 2),
        minimum_resistivity_ohm_m=float(np.min(component_values)),
        maximum_resistivity_ohm_m=float(np.max(component_values)),
        mean_resistivity_ohm_m=float(np.average(component_values, weights=cell_volumes)),
        touches_analysis_boundary=touches_boundary,
    )


def build_conductor_analysis(
    model_id: str,
    validation: PairValidation,
    *,
    core_threshold_ohm_m: float = DEFAULT_CORE_THRESHOLD_OHM_M,
    envelope_threshold_ohm_m: float = DEFAULT_ENVELOPE_THRESHOLD_OHM_M,
    minimum_cell_count: int = DEFAULT_MINIMUM_CELL_COUNT,
    minimum_core_cell_count: int = DEFAULT_MINIMUM_CORE_CELL_COUNT,
    minimum_layer_count: int = DEFAULT_MINIMUM_LAYER_COUNT,
    minimum_volume_m3: float = DEFAULT_MINIMUM_VOLUME_M3,
) -> ConductorAnalysisResponse:
    model = validation.model
    core = validation.core
    maximum_layer = maximum_display_layer_one_based(validation)
    values = model.resistivity_ohm_m[
        :maximum_layer,
        core.northing.start_index : core.northing.stop_index,
        core.easting.start_index : core.easting.stop_index,
    ]
    northing_edges = model.northing_edges_m[
        core.northing.start_index : core.northing.stop_index + 1
    ]
    easting_edges = model.easting_edges_m[
        core.easting.start_index : core.easting.stop_index + 1
    ]
    northing_centres = (northing_edges[:-1] + northing_edges[1:]) / 2
    easting_centres = (easting_edges[:-1] + easting_edges[1:]) / 2
    depth_edges = model.depth_edges_m[: maximum_layer + 1]
    depth_centres = (depth_edges[:-1] + depth_edges[1:]) / 2
    northing_widths = model.northing_widths_m[
        core.northing.start_index : core.northing.stop_index
    ]
    easting_widths = model.easting_widths_m[
        core.easting.start_index : core.easting.stop_index
    ]
    depth_thicknesses = model.depth_thicknesses_m[:maximum_layer]
    envelope_mask = values <= envelope_threshold_ohm_m
    layer_size = values.shape[1] * values.shape[2]
    accepted: list[_ComponentMetrics] = []
    for component in _component_indices(envelope_mask):
        depth_indices = component // layer_size
        component_values = values.ravel()[component]
        core_cell_count = int(np.count_nonzero(component_values <= core_threshold_ohm_m))
        if core_cell_count < minimum_core_cell_count:
            continue
        if component.size < minimum_cell_count:
            continue
        if np.unique(depth_indices).size < minimum_layer_count:
            continue
        metrics = _metrics_for_component(
            component,
            values,
            northing_centres,
            easting_centres,
            depth_centres,
            northing_widths,
            easting_widths,
            depth_thicknesses,
            envelope_mask,
            core_threshold_ohm_m,
        )
        if metrics.volume_m3 < minimum_volume_m3:
            continue
        accepted.append(metrics)

    accepted.sort(
        key=lambda item: (
            item.centroid_easting_m,
            -item.centroid_northing_m,
            item.centroid_depth_m,
        )
    )
    candidates: list[ConductorCandidate] = []
    for index, metrics in enumerate(accepted, start=1):
        centroid_longitude, centroid_latitude = validation.georeference.local_to_wgs84(
            np.asarray((metrics.centroid_northing_m,)),
            np.asarray((metrics.centroid_easting_m,)),
        )
        label_longitude, label_latitude = validation.georeference.local_to_wgs84(
            np.asarray((metrics.label_northing_m,)),
            np.asarray((metrics.label_easting_m,)),
        )
        candidates.append(
            ConductorCandidate(
                display_id=f"C{index}",
                cell_count=metrics.cell_count,
                core_cell_count=metrics.core_cell_count,
                shell_cell_count=metrics.shell_cell_count,
                interior_cell_count=metrics.cell_count - metrics.shell_cell_count,
                layer_count=metrics.bottom_layer_one_based - metrics.top_layer_one_based + 1,
                top_layer_one_based=metrics.top_layer_one_based,
                bottom_layer_one_based=metrics.bottom_layer_one_based,
                top_depth_m=metrics.top_depth_m,
                bottom_depth_m=metrics.bottom_depth_m,
                volume_m3=metrics.volume_m3,
                centroid=ConductorPosition(
                    longitude_deg=float(centroid_longitude[0]),
                    latitude_deg=float(centroid_latitude[0]),
                    depth_m=metrics.centroid_depth_m,
                ),
                label_position=ConductorPosition(
                    longitude_deg=float(label_longitude[0]),
                    latitude_deg=float(label_latitude[0]),
                    depth_m=metrics.label_depth_m,
                ),
                resistivity=ConductorResistivityStatistics(
                    minimum_ohm_m=metrics.minimum_resistivity_ohm_m,
                    maximum_ohm_m=metrics.maximum_resistivity_ohm_m,
                    mean_ohm_m=metrics.mean_resistivity_ohm_m,
                ),
                touches_analysis_boundary=metrics.touches_analysis_boundary,
            )
        )

    return ConductorAnalysisResponse(
        model_id=model_id,
        analysis_layer_count=maximum_layer,
        analysis_bottom_depth_m=float(depth_edges[-1]),
        candidate_count=len(candidates),
        parameters=ConductorAnalysisParameters(
            core_threshold_ohm_m=core_threshold_ohm_m,
            envelope_threshold_ohm_m=envelope_threshold_ohm_m,
            minimum_cell_count=minimum_cell_count,
            minimum_core_cell_count=minimum_core_cell_count,
            minimum_layer_count=minimum_layer_count,
            minimum_volume_m3=minimum_volume_m3,
        ),
        candidates=tuple(candidates),
    )

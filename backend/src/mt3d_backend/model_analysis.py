from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import numpy.typing as npt

from mt3d_backend.parsers.rho import RhoModel


FloatArray = npt.NDArray[np.float64]


class ModelAnalysisError(ValueError):
    """Raised when a model does not contain an identifiable core region."""


@dataclass(frozen=True, slots=True)
class CoreAxis:
    start_index: int
    stop_index: int
    cell_width_m: float
    minimum_edge_m: float
    maximum_edge_m: float

    @property
    def cell_count(self) -> int:
        return self.stop_index - self.start_index

    def summary(self) -> dict[str, Any]:
        return {
            "start_index_zero_based": self.start_index,
            "stop_index_exclusive_zero_based": self.stop_index,
            "first_cell_one_based": self.start_index + 1,
            "last_cell_one_based": self.stop_index,
            "cell_count": self.cell_count,
            "cell_width_m": self.cell_width_m,
            "edge_range_m": [self.minimum_edge_m, self.maximum_edge_m],
        }


@dataclass(frozen=True, slots=True)
class CoreRegion:
    northing: CoreAxis
    easting: CoreAxis

    @property
    def horizontal_cell_count(self) -> int:
        return self.northing.cell_count * self.easting.cell_count

    def summary(self) -> dict[str, Any]:
        return {
            "definition": "longest central contiguous run of minimum cell width",
            "northing": self.northing.summary(),
            "easting": self.easting.summary(),
            "horizontal_cell_count": self.horizontal_cell_count,
            "width_northing_m": self.northing.maximum_edge_m - self.northing.minimum_edge_m,
            "width_easting_m": self.easting.maximum_edge_m - self.easting.minimum_edge_m,
        }


def _contiguous_true_runs(mask: npt.NDArray[np.bool_]) -> list[tuple[int, int]]:
    padded = np.concatenate(([False], mask, [False])).astype(np.int8)
    changes = np.diff(padded)
    starts = np.flatnonzero(changes == 1)
    stops = np.flatnonzero(changes == -1)
    return [(int(start), int(stop)) for start, stop in zip(starts, stops, strict=True)]


def detect_core_axis(widths_m: FloatArray, edges_m: FloatArray) -> CoreAxis:
    if widths_m.ndim != 1 or edges_m.shape != (widths_m.size + 1,):
        raise ModelAnalysisError("axis widths and edges have incompatible shapes")
    minimum = float(np.min(widths_m))
    mask = np.isclose(widths_m, minimum, rtol=1e-9, atol=max(1e-6, minimum * 1e-9))
    runs = _contiguous_true_runs(mask)
    if not runs:
        raise ModelAnalysisError("no minimum-width core cells found")
    midpoint = widths_m.size / 2.0
    start, stop = min(
        runs,
        key=lambda run: (-(run[1] - run[0]), abs(((run[0] + run[1]) / 2.0) - midpoint)),
    )
    return CoreAxis(
        start_index=start,
        stop_index=stop,
        cell_width_m=minimum,
        minimum_edge_m=float(edges_m[start]),
        maximum_edge_m=float(edges_m[stop]),
    )


def detect_core_region(model: RhoModel) -> CoreRegion:
    return CoreRegion(
        northing=detect_core_axis(model.northing_widths_m, model.northing_edges_m),
        easting=detect_core_axis(model.easting_widths_m, model.easting_edges_m),
    )


def layer_change_statistics(model: RhoModel, core: CoreRegion) -> list[dict[str, Any]]:
    values = model.resistivity_ohm_m[
        :,
        core.northing.start_index : core.northing.stop_index,
        core.easting.start_index : core.easting.stop_index,
    ]
    log_values = np.log10(values)
    output: list[dict[str, Any]] = []
    for index, layer in enumerate(log_values):
        statistics: dict[str, Any] = {
            "layer_one_based": index + 1,
            "top_depth_m": float(model.depth_edges_m[index]),
            "bottom_depth_m": float(model.depth_edges_m[index + 1]),
            "median_log10_resistivity": float(np.median(layer)),
            "minimum_resistivity_ohm_m": float(np.min(values[index])),
            "maximum_resistivity_ohm_m": float(np.max(values[index])),
            "median_absolute_change_from_previous_decades": None,
            "p90_absolute_change_from_previous_decades": None,
            "fraction_changed_over_0_05_decades": None,
        }
        if index > 0:
            change = np.abs(layer - log_values[index - 1])
            statistics.update(
                {
                    "median_absolute_change_from_previous_decades": float(np.median(change)),
                    "p90_absolute_change_from_previous_decades": float(np.percentile(change, 90)),
                    "fraction_changed_over_0_05_decades": float(np.mean(change > 0.05)),
                }
            )
        output.append(statistics)
    return output

from pathlib import Path
from typing import cast

import numpy as np

from mt3d_backend.conductor_analysis import (
    _component_indices,
    _shell_cell_count,
    build_conductor_analysis,
)
from mt3d_backend.georeference import SimilarityGeoreference
from mt3d_backend.model_analysis import CoreAxis, CoreRegion
from mt3d_backend.pair_validation import PairValidation
from mt3d_backend.parsers.dat import ModemData
from mt3d_backend.parsers.rho import RhoModel


def _validation(values: np.ndarray) -> PairValidation:
    depth_count, northing_count, easting_count = values.shape
    northing_widths = np.full(northing_count, 2.0)
    easting_widths = np.full(easting_count, 3.0)
    depth_widths = np.full(depth_count, 4.0)
    northing_edges = np.concatenate(([0.0], np.cumsum(northing_widths)))
    easting_edges = np.concatenate(([0.0], np.cumsum(easting_widths)))
    depth_edges = np.concatenate(([0.0], np.cumsum(depth_widths)))
    model = RhoModel(
        source_path=Path("synthetic.rho"),
        storage_mode="LINEAR",
        northing_widths_m=northing_widths,
        easting_widths_m=easting_widths,
        depth_thicknesses_m=depth_widths,
        northing_edges_m=northing_edges,
        easting_edges_m=easting_edges,
        depth_edges_m=depth_edges,
        resistivity_ohm_m=values.astype(np.float64),
        source_origin_m=np.zeros(3),
        source_rotation_deg=0.0,
    )
    core = CoreRegion(
        northing=CoreAxis(0, northing_count, 2.0, 0.0, float(northing_edges[-1])),
        easting=CoreAxis(0, easting_count, 3.0, 0.0, float(easting_edges[-1])),
    )
    georeference = SimilarityGeoreference(
        utm_epsg=32645,
        scale=1.0,
        rotation_deg=0.0,
        a=1.0,
        b=0.0,
        translation_easting_m=500_000.0,
        translation_northing_m=3_500_000.0,
        station_names=("A", "B"),
        residuals_m=np.zeros(2),
    )
    return PairValidation(
        model=model,
        data=cast(ModemData, None),
        core=core,
        georeference=georeference,
        stations_in_model=0,
        stations_in_core=0,
        layer_statistics=(),
    )


def test_face_connectivity_does_not_join_corner_only_cells() -> None:
    mask = np.zeros((2, 2, 2), dtype=np.bool_)
    mask[0, 0, 0] = True
    mask[1, 1, 1] = True

    components = _component_indices(mask)

    assert len(components) == 2
    assert [component.size for component in components] == [1, 1]


def test_shell_detection_finds_one_interior_cell_in_three_cube() -> None:
    mask = np.ones((3, 3, 3), dtype=np.bool_)
    component = np.arange(mask.size, dtype=np.int64)

    shell_count, touches_boundary = _shell_cell_count(component, mask)

    assert shell_count == 26
    assert touches_boundary is True


def test_candidates_are_filtered_and_numbered_stably_west_to_east() -> None:
    values = np.full((4, 4, 7), 100.0)
    values[0:3, 0:2, 0:2] = 20.0
    values[0, 0, 0] = 5.0
    values[1:4, 2:4, 5:7] = 25.0
    values[1, 2, 5] = 8.0
    values[0:2, 0, 3] = 5.0  # Too small and too thin to receive a C number.

    result = build_conductor_analysis(
        "model-1",
        _validation(values),
        minimum_cell_count=10,
        minimum_core_cell_count=1,
        minimum_layer_count=3,
        minimum_volume_m3=1.0,
    )

    assert result.status == "provisional_candidate_analysis"
    assert result.mask_status == "core_region_only"
    assert result.candidate_count == 2
    assert [candidate.display_id for candidate in result.candidates] == ["C1", "C2"]
    assert [candidate.cell_count for candidate in result.candidates] == [12, 12]
    assert [candidate.core_cell_count for candidate in result.candidates] == [1, 1]
    assert all(candidate.layer_count == 3 for candidate in result.candidates)
    assert all(candidate.volume_m3 == 288.0 for candidate in result.candidates)
    assert result.candidates[0].centroid.longitude_deg < result.candidates[1].centroid.longitude_deg
    assert result.candidates[0].resistivity.minimum_ohm_m == 5.0
    assert result.candidates[1].resistivity.minimum_ohm_m == 8.0

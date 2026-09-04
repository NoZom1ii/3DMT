from pathlib import Path

import numpy as np
import pytest

from mt3d_backend.parsers.rho import RhoParseError, parse_rho
from mt3d_backend.validation import validate_rho_against_xyz


def write_model(tmp_path: Path, header: str = "2 3 2 0 LINEAR") -> Path:
    path = tmp_path / "synthetic.rho"
    path.write_text(
        "\n".join(
            [
                "# synthetic model",
                header,
                "1 1",
                "10 10 10",
                "100 200",
                "11 1 12 2 13 3",
                "111 101 112 102 113 103",
                "100 200 0",
                "0",
            ]
        ),
        encoding="utf-8",
    )
    return path


def test_parser_converts_matlab_file_order_to_standard_axes(tmp_path: Path) -> None:
    model = parse_rho(write_model(tmp_path))

    assert model.shape == (2, 2, 3)
    np.testing.assert_array_equal(
        model.resistivity_ohm_m,
        np.array(
            [
                [[1, 2, 3], [11, 12, 13]],
                [[101, 102, 103], [111, 112, 113]],
            ],
            dtype=np.float64,
        ),
    )


def test_parser_preserves_true_grid_and_computes_edges(tmp_path: Path) -> None:
    model = parse_rho(write_model(tmp_path))

    np.testing.assert_array_equal(model.northing_edges_m, [100, 101, 102])
    np.testing.assert_array_equal(model.easting_edges_m, [200, 210, 220, 230])
    np.testing.assert_array_equal(model.depth_edges_m, [0, 100, 300])
    assert model.cell_count == 12
    assert model.resistivity_ohm_m[-1, -1, -1] == 113


def test_parser_rejects_unimplemented_storage_mode(tmp_path: Path) -> None:
    with pytest.raises(RhoParseError, match="not supported"):
        parse_rho(write_model(tmp_path, header="2 3 2 0 LOGE"))


def test_parser_rejects_numeric_count_mismatch(tmp_path: Path) -> None:
    path = write_model(tmp_path)
    path.write_text(path.read_text(encoding="utf-8") + "\n999", encoding="utf-8")

    with pytest.raises(RhoParseError, match="count mismatch"):
        parse_rho(path)


def test_xyz_validation_uses_layer_top_and_third_column_only(tmp_path: Path) -> None:
    model = parse_rho(write_model(tmp_path))
    xyz_directory = tmp_path / "xyz"
    xyz_directory.mkdir()

    for filename, layer_index in (("Horizontal0km.xyz", 0), ("Horizontal-0.1km.xyz", 1)):
        log_values = np.log10(model.resistivity_ohm_m[layer_index]).reshape(-1)
        rows = np.column_stack(
            (
                np.linspace(80.0, 81.0, log_values.size),
                np.linspace(30.0, 31.0, log_values.size),
                log_values,
            )
        )
        np.savetxt(xyz_directory / filename, rows, fmt="%.8f")

    result = validate_rho_against_xyz(model, xyz_directory)

    assert result.files_compared == 2
    assert result.values_compared == 12
    assert result.maximum_absolute_log10_error < 5e-8

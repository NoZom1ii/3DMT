from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from mt3d_backend.parsers.rho import RhoModel


XYZ_LAYER_PATTERN = re.compile(
    r"^Horizontal(?P<depth>-?\d+(?:\.\d+)?)km\.xyz$",
    re.IGNORECASE,
)


class XyzValidationError(ValueError):
    """Raised when derived XYZ files cannot validate a parsed model."""


@dataclass(frozen=True, slots=True)
class XyzValidationResult:
    files_compared: int
    values_compared: int
    maximum_absolute_log10_error: float

    def summary(self) -> dict[str, Any]:
        return {
            "status": "ok",
            "validation": "rho_values_vs_matlab_xyz_log10_values",
            "files_compared": self.files_compared,
            "values_compared": self.values_compared,
            "maximum_absolute_log10_error": self.maximum_absolute_log10_error,
            "coordinate_columns_used": False,
        }


def validate_rho_against_xyz(
    model: RhoModel,
    xyz_directory: str | Path,
    *,
    depth_tolerance_m: float = 0.51,
) -> XyzValidationResult:
    """Compare model values with MATLAB-derived XYZ third columns only."""

    directory = Path(xyz_directory).expanduser().resolve()
    if not directory.is_dir():
        raise XyzValidationError(f"XYZ directory does not exist: {directory}")

    layer_files: list[tuple[float, Path]] = []
    for path in directory.iterdir():
        match = XYZ_LAYER_PATTERN.match(path.name)
        if match:
            signed_depth_km = float(match.group("depth"))
            layer_files.append((-signed_depth_km * 1000.0, path))

    if not layer_files:
        raise XyzValidationError(f"no Horizontal*.xyz layer files found in {directory}")

    layer_top_edges = model.depth_edges_m[:-1]
    maximum_error = 0.0
    values_compared = 0

    for depth_top_m, path in sorted(layer_files, key=lambda item: item[0]):
        layer_index = int(np.argmin(np.abs(layer_top_edges - depth_top_m)))
        depth_error = abs(float(layer_top_edges[layer_index]) - depth_top_m)
        if depth_error > depth_tolerance_m:
            raise XyzValidationError(
                f"{path.name} does not match a model layer top within "
                f"{depth_tolerance_m} m (nearest difference {depth_error:.6g} m)"
            )

        try:
            observed_log10 = np.loadtxt(path, dtype=np.float64, usecols=2, ndmin=1)
        except (OSError, ValueError) as error:
            raise XyzValidationError(f"failed to read {path.name}: {error}") from error

        expected_log10 = np.log10(model.resistivity_ohm_m[layer_index]).reshape(-1)
        if observed_log10.size != expected_log10.size:
            raise XyzValidationError(
                f"{path.name} row count mismatch: expected {expected_log10.size}, "
                f"found {observed_log10.size}"
            )

        layer_error = float(np.max(np.abs(observed_log10 - expected_log10)))
        maximum_error = max(maximum_error, layer_error)
        values_compared += int(observed_log10.size)

    return XyzValidationResult(
        files_compared=len(layer_files),
        values_compared=values_compared,
        maximum_absolute_log10_error=maximum_error,
    )

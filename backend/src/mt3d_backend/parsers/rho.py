from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt


FloatArray = npt.NDArray[np.float64]


class RhoParseError(ValueError):
    """Raised when a .rho file violates the supported parser contract."""


@dataclass(frozen=True, slots=True)
class RhoModel:
    """Validated model in the project standard axis order."""

    source_path: Path
    storage_mode: str
    northing_widths_m: FloatArray
    easting_widths_m: FloatArray
    depth_thicknesses_m: FloatArray
    northing_edges_m: FloatArray
    easting_edges_m: FloatArray
    depth_edges_m: FloatArray
    resistivity_ohm_m: FloatArray
    source_origin_m: FloatArray
    source_rotation_deg: float

    @property
    def shape(self) -> tuple[int, int, int]:
        return self.resistivity_ohm_m.shape

    @property
    def cell_count(self) -> int:
        return int(self.resistivity_ohm_m.size)

    def summary(self) -> dict[str, Any]:
        depth_count, northing_count, easting_count = self.shape
        return {
            "status": "ok",
            "source_path": str(self.source_path),
            "storage_mode": self.storage_mode,
            "axis_order": ["depth", "northing", "easting"],
            "shape": {
                "depth": depth_count,
                "northing": northing_count,
                "easting": easting_count,
            },
            "cell_count": self.cell_count,
            "source_origin_m": self.source_origin_m.tolist(),
            "source_rotation_deg": self.source_rotation_deg,
            "resistivity_ohm_m": {
                "minimum": float(np.min(self.resistivity_ohm_m)),
                "maximum": float(np.max(self.resistivity_ohm_m)),
            },
            "depth_range_m": [
                float(self.depth_edges_m[0]),
                float(self.depth_edges_m[-1]),
            ],
            "georeference_status": "pending_validation",
        }


def _parse_positive_int(value: str, name: str) -> int:
    try:
        parsed = int(value)
    except ValueError as error:
        raise RhoParseError(f"{name} must be an integer, got {value!r}") from error
    if parsed <= 0:
        raise RhoParseError(f"{name} must be positive, got {parsed}")
    return parsed


def _horizontal_edges(widths: FloatArray, origin_m: float) -> FloatArray:
    edges = np.concatenate((np.array([0.0]), np.cumsum(widths, dtype=np.float64)))
    if origin_m == 0.0:
        edges -= (edges[-1] - edges[0]) / 2.0
    else:
        edges += origin_m
    return edges


def _require_finite_positive(values: FloatArray, name: str) -> None:
    if not np.all(np.isfinite(values)):
        raise RhoParseError(f"{name} contains non-finite values")
    if np.any(values <= 0.0):
        raise RhoParseError(f"{name} must contain only positive values")


def parse_rho(path: str | Path) -> RhoModel:
    """Parse the current confirmed LINEAR, Nidx=0 ModEM/WS .rho format."""

    source_path = Path(path).expanduser().resolve()
    lines = source_path.read_text(encoding="utf-8").splitlines()

    header_index = next(
        (
            index
            for index, line in enumerate(lines)
            if line.strip() and not line.lstrip().startswith("#")
        ),
        None,
    )
    if header_index is None:
        raise RhoParseError("file does not contain a model header")

    header = lines[header_index].split()
    if len(header) < 5:
        raise RhoParseError(
            "model header must contain Nx Ny Nz Nidx StorageMode"
        )

    nx = _parse_positive_int(header[0], "Nx")
    ny = _parse_positive_int(header[1], "Ny")
    nz = _parse_positive_int(header[2], "Nz")
    try:
        nidx = int(header[3])
    except ValueError as error:
        raise RhoParseError(f"Nidx must be an integer, got {header[3]!r}") from error

    storage_mode = header[4].upper()
    if nidx != 0:
        raise RhoParseError(
            f"indexed resistivity (Nidx={nidx}) is not supported in this milestone"
        )
    if storage_mode != "LINEAR":
        raise RhoParseError(
            f"storage mode {storage_mode!r} is not supported; expected 'LINEAR'"
        )

    numeric_text = "\n".join(lines[header_index + 1 :])
    values = np.fromstring(numeric_text, dtype=np.float64, sep=" ")
    cell_count = nx * ny * nz
    expected_count = nx + ny + nz + cell_count + 4
    if values.size != expected_count:
        raise RhoParseError(
            "numeric value count mismatch: "
            f"expected {expected_count}, found {values.size}"
        )

    cursor = 0
    northing_widths = values[cursor : cursor + nx].copy()
    cursor += nx
    easting_widths = values[cursor : cursor + ny].copy()
    cursor += ny
    depth_thicknesses = values[cursor : cursor + nz].copy()
    cursor += nz
    source_values = values[cursor : cursor + cell_count]
    cursor += cell_count
    source_origin = values[cursor : cursor + 3].copy()
    cursor += 3
    source_rotation = float(values[cursor])

    _require_finite_positive(northing_widths, "northing cell widths")
    _require_finite_positive(easting_widths, "easting cell widths")
    _require_finite_positive(depth_thicknesses, "depth cell thicknesses")
    _require_finite_positive(source_values, "resistivity")
    if not np.all(np.isfinite(source_origin)):
        raise RhoParseError("origin contains non-finite values")
    if not np.isfinite(source_rotation):
        raise RhoParseError("rotation is not finite")

    # File order follows MATLAB read_wsmodel.m:
    # depth k -> Model Y j -> Model X i from Nx down to 1.
    # Convert to the project convention [depth, northing, easting].
    resistivity = (
        source_values.reshape((nz, ny, nx))[:, :, ::-1]
        .transpose((0, 2, 1))
        .copy()
    )

    northing_edges = _horizontal_edges(northing_widths, float(source_origin[0]))
    easting_edges = _horizontal_edges(easting_widths, float(source_origin[1]))
    depth_edges = np.concatenate(
        (np.array([0.0]), np.cumsum(depth_thicknesses, dtype=np.float64))
    )

    return RhoModel(
        source_path=source_path,
        storage_mode=storage_mode,
        northing_widths_m=northing_widths,
        easting_widths_m=easting_widths,
        depth_thicknesses_m=depth_thicknesses,
        northing_edges_m=northing_edges,
        easting_edges_m=easting_edges,
        depth_edges_m=depth_edges,
        resistivity_ohm_m=resistivity,
        source_origin_m=source_origin,
        source_rotation_deg=source_rotation,
    )

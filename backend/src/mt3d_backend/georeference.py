from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import numpy.typing as npt
from pyproj import CRS, Transformer

from mt3d_backend.parsers.dat import ModemData


FloatArray = npt.NDArray[np.float64]


class GeoreferenceError(ValueError):
    """Raised when station control points cannot define a georeference."""


@dataclass(frozen=True, slots=True)
class SimilarityGeoreference:
    utm_epsg: int
    scale: float
    rotation_deg: float
    a: float
    b: float
    translation_easting_m: float
    translation_northing_m: float
    station_names: tuple[str, ...]
    residuals_m: FloatArray

    def local_to_utm(
        self,
        local_northing_m: npt.ArrayLike,
        local_easting_m: npt.ArrayLike,
    ) -> tuple[FloatArray, FloatArray]:
        northing = np.asarray(local_northing_m, dtype=np.float64)
        easting = np.asarray(local_easting_m, dtype=np.float64)
        utm_easting = self.a * easting - self.b * northing + self.translation_easting_m
        utm_northing = self.b * easting + self.a * northing + self.translation_northing_m
        return utm_easting, utm_northing

    def local_to_wgs84(
        self,
        local_northing_m: npt.ArrayLike,
        local_easting_m: npt.ArrayLike,
    ) -> tuple[FloatArray, FloatArray]:
        utm_easting, utm_northing = self.local_to_utm(
            local_northing_m,
            local_easting_m,
        )
        transformer = Transformer.from_crs(
            CRS.from_epsg(self.utm_epsg),
            CRS.from_epsg(4326),
            always_xy=True,
        )
        longitude, latitude = transformer.transform(utm_easting, utm_northing)
        return np.asarray(longitude, dtype=np.float64), np.asarray(latitude, dtype=np.float64)

    def summary(self) -> dict[str, Any]:
        warnings: list[str] = []
        maximum_residual = float(np.max(self.residuals_m))
        if maximum_residual > 250.0:
            warnings.append("maximum station residual exceeds 250 m")
        if abs(self.scale - 1.0) > 0.01:
            warnings.append("fitted scale differs from 1 by more than 1 percent")
        return {
            "method": "WGS84 to inferred UTM plus 2D similarity fit",
            "utm_epsg": self.utm_epsg,
            "scale": self.scale,
            "rotation_deg": self.rotation_deg,
            "translation_easting_m": self.translation_easting_m,
            "translation_northing_m": self.translation_northing_m,
            "station_count": len(self.station_names),
            "residual_m": {
                "mean": float(np.mean(self.residuals_m)),
                "median": float(np.median(self.residuals_m)),
                "p95": float(np.percentile(self.residuals_m, 95)),
                "maximum": maximum_residual,
            },
            "status": "warning" if warnings else "ok",
            "warnings": warnings,
        }


def _utm_epsg_for_wgs84(latitude_deg: FloatArray, longitude_deg: FloatArray) -> int:
    if latitude_deg.size == 0:
        raise GeoreferenceError("at least one station is required")
    median_latitude = float(np.median(latitude_deg))
    median_longitude = float(np.median(longitude_deg))
    zone = min(60, max(1, int(np.floor((median_longitude + 180.0) / 6.0)) + 1))
    return (32600 if median_latitude >= 0.0 else 32700) + zone


def fit_station_georeference(data: ModemData) -> SimilarityGeoreference:
    if len(data.stations) < 2:
        raise GeoreferenceError("at least two unique stations are required")
    latitude = np.array([station.latitude_deg for station in data.stations])
    longitude = np.array([station.longitude_deg for station in data.stations])
    local_northing = np.array([station.local_northing_m for station in data.stations])
    local_easting = np.array([station.local_easting_m for station in data.stations])
    utm_epsg = _utm_epsg_for_wgs84(latitude, longitude)
    transformer = Transformer.from_crs(
        CRS.from_epsg(4326),
        CRS.from_epsg(utm_epsg),
        always_xy=True,
    )
    observed_easting, observed_northing = transformer.transform(longitude, latitude)
    observed_easting = np.asarray(observed_easting, dtype=np.float64)
    observed_northing = np.asarray(observed_northing, dtype=np.float64)

    design = np.zeros((2 * len(data.stations), 4), dtype=np.float64)
    target = np.zeros(2 * len(data.stations), dtype=np.float64)
    design[0::2, :] = np.column_stack(
        (local_easting, -local_northing, np.ones_like(local_easting), np.zeros_like(local_easting))
    )
    design[1::2, :] = np.column_stack(
        (local_northing, local_easting, np.zeros_like(local_easting), np.ones_like(local_easting))
    )
    target[0::2] = observed_easting
    target[1::2] = observed_northing
    parameters, _, rank, _ = np.linalg.lstsq(design, target, rcond=None)
    if rank < 4:
        raise GeoreferenceError("station geometry is insufficient for a similarity transform")
    a, b, translation_easting, translation_northing = parameters
    predicted_easting = a * local_easting - b * local_northing + translation_easting
    predicted_northing = b * local_easting + a * local_northing + translation_northing
    residuals = np.hypot(
        predicted_easting - observed_easting,
        predicted_northing - observed_northing,
    )
    return SimilarityGeoreference(
        utm_epsg=utm_epsg,
        scale=float(np.hypot(a, b)),
        rotation_deg=float(np.degrees(np.arctan2(b, a))),
        a=float(a),
        b=float(b),
        translation_easting_m=float(translation_easting),
        translation_northing_m=float(translation_northing),
        station_names=tuple(station.name for station in data.stations),
        residuals_m=residuals,
    )

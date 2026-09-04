from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from mt3d_backend.georeference import SimilarityGeoreference, fit_station_georeference
from mt3d_backend.model_analysis import CoreRegion, detect_core_region, layer_change_statistics
from mt3d_backend.parsers.dat import ModemData
from mt3d_backend.parsers.rho import RhoModel


@dataclass(frozen=True, slots=True)
class PairValidation:
    model: RhoModel
    data: ModemData
    core: CoreRegion
    georeference: SimilarityGeoreference
    stations_in_model: int
    stations_in_core: int
    layer_statistics: tuple[dict[str, Any], ...]

    def _core_wgs84_ring(self) -> list[list[float]]:
        northing = np.array(
            [
                self.core.northing.minimum_edge_m,
                self.core.northing.minimum_edge_m,
                self.core.northing.maximum_edge_m,
                self.core.northing.maximum_edge_m,
                self.core.northing.minimum_edge_m,
            ]
        )
        easting = np.array(
            [
                self.core.easting.minimum_edge_m,
                self.core.easting.maximum_edge_m,
                self.core.easting.maximum_edge_m,
                self.core.easting.minimum_edge_m,
                self.core.easting.minimum_edge_m,
            ]
        )
        longitude, latitude = self.georeference.local_to_wgs84(northing, easting)
        return [[float(lon), float(lat)] for lon, lat in zip(longitude, latitude, strict=True)]

    def summary(self, include_layer_statistics: bool = True) -> dict[str, Any]:
        ring = self._core_wgs84_ring()
        longitudes = [coordinate[0] for coordinate in ring]
        latitudes = [coordinate[1] for coordinate in ring]
        result: dict[str, Any] = {
            "status": "ok",
            "rho_path": str(self.model.source_path),
            "dat_path": str(self.data.source_path),
            "model_shape": {
                "depth": self.model.shape[0],
                "northing": self.model.shape[1],
                "easting": self.model.shape[2],
            },
            "station_count": len(self.data.stations),
            "stations_in_full_model": self.stations_in_model,
            "stations_in_core": self.stations_in_core,
            "core": self.core.summary(),
            "core_wgs84_bounds": {
                "longitude_deg": [min(longitudes), max(longitudes)],
                "latitude_deg": [min(latitudes), max(latitudes)],
            },
            "georeference": self.georeference.summary(),
            "source_rotation_deg": self.model.source_rotation_deg,
        }
        if include_layer_statistics:
            result["layer_change_statistics"] = list(self.layer_statistics)
        return result

    def geojson(self) -> dict[str, Any]:
        features: list[dict[str, Any]] = []
        for station, residual in zip(
            self.data.stations,
            self.georeference.residuals_m,
            strict=True,
        ):
            features.append(
                {
                    "type": "Feature",
                    "geometry": {
                        "type": "Point",
                        "coordinates": [station.longitude_deg, station.latitude_deg],
                    },
                    "properties": {
                        "feature_type": "station_control",
                        "name": station.name,
                        "local_northing_m": station.local_northing_m,
                        "local_easting_m": station.local_easting_m,
                        "residual_m": float(residual),
                    },
                }
            )
        features.append(
            {
                "type": "Feature",
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [self._core_wgs84_ring()],
                },
                "properties": {
                    "feature_type": "model_core_boundary",
                    "northing_cell_count": self.core.northing.cell_count,
                    "easting_cell_count": self.core.easting.cell_count,
                },
            }
        )
        return {
            "type": "FeatureCollection",
            "name": "mt3d_georeference_preview",
            "crs_note": "RFC 7946 WGS84 longitude/latitude",
            "features": features,
        }

    def write_geojson(self, path: str | Path) -> Path:
        output_path = Path(path).expanduser().resolve()
        output_path.write_text(
            json.dumps(self.geojson(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return output_path


def validate_rho_dat(model: RhoModel, data: ModemData) -> PairValidation:
    core = detect_core_region(model)
    georeference = fit_station_georeference(data)
    northing = np.array([station.local_northing_m for station in data.stations])
    easting = np.array([station.local_easting_m for station in data.stations])
    in_model = (
        (northing >= model.northing_edges_m[0])
        & (northing <= model.northing_edges_m[-1])
        & (easting >= model.easting_edges_m[0])
        & (easting <= model.easting_edges_m[-1])
    )
    in_core = (
        (northing >= core.northing.minimum_edge_m)
        & (northing <= core.northing.maximum_edge_m)
        & (easting >= core.easting.minimum_edge_m)
        & (easting <= core.easting.maximum_edge_m)
    )
    return PairValidation(
        model=model,
        data=data,
        core=core,
        georeference=georeference,
        stations_in_model=int(np.count_nonzero(in_model)),
        stations_in_core=int(np.count_nonzero(in_core)),
        layer_statistics=tuple(layer_change_statistics(model, core)),
    )

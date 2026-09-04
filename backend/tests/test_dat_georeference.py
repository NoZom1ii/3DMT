from pathlib import Path

import numpy as np
import pytest
from pyproj import Transformer

from mt3d_backend.georeference import fit_station_georeference
from mt3d_backend.model_analysis import detect_core_region, layer_change_statistics
from mt3d_backend.pair_validation import validate_rho_dat
from mt3d_backend.parsers.dat import DatParseError, parse_dat
from mt3d_backend.parsers.rho import parse_rho


def write_rho(tmp_path: Path) -> Path:
    path = tmp_path / "pair.rho"
    values = " ".join(str(value) for value in range(1, 61))
    path.write_text(
        "\n".join(
            [
                "# synthetic pair model",
                "4 5 3 0 LINEAR",
                "10 2 2 10",
                "10 3 3 3 10",
                "100 200 300",
                values,
                "0 0 0",
                "0",
            ]
        ),
        encoding="utf-8",
    )
    return path


def _record(
    period: float,
    name: str,
    latitude: float,
    longitude: float,
    northing: float,
    easting: float,
    component: str,
) -> str:
    return (
        f"{period:.6e} {name} {latitude:.9f} {longitude:.9f} "
        f"{northing:.3f} {easting:.3f} 0.000 {component} 1.0 2.0 3.0"
    )


def write_dat(tmp_path: Path, inconsistent_station: bool = False) -> Path:
    path = tmp_path / "pair.dat"
    local_points = [(-1.0, -2.0), (1.0, 0.0), (0.5, 2.0)]
    names = ["A", "B", "C"]
    inverse = Transformer.from_crs(32645, 4326, always_xy=True)
    stations: list[tuple[str, float, float, float, float]] = []
    for name, (northing, easting) in zip(names, local_points, strict=True):
        longitude, latitude = inverse.transform(500000.0 + easting, 3500000.0 + northing)
        stations.append((name, latitude, longitude, northing, easting))

    lines = [
        "# synthetic ModEM data",
        "> Full_Impedance",
        "> exp(+i\\omega t)",
        "> [mV/km]/[nT]",
        "> 0.00",
        "> 0.000 0.000",
        "> 2 3",
    ]
    for period in (1.0, 10.0):
        for station in stations:
            for component in ("ZXX", "ZXY", "ZYX", "ZYY"):
                lines.append(_record(period, *station, component))
    lines.extend(
        [
            "> Full_Vertical_Components",
            "> exp(+i\\omega t)",
            "> []",
            "> 0.00",
            "> 0.000 0.000",
            "> 2 3",
        ]
    )
    for period in (1.0, 10.0):
        for index, station in enumerate(stations):
            if inconsistent_station and index == 0 and period == 1.0:
                changed = list(station)
                changed[3] += 1.0
                station = tuple(changed)  # type: ignore[assignment]
            for component in ("TX", "TY"):
                lines.append(_record(period, *station, component))
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def test_dat_parser_extracts_blocks_and_unique_stations(tmp_path: Path) -> None:
    data = parse_dat(write_dat(tmp_path))

    assert len(data.stations) == 3
    assert len(data.periods_s) == 2
    assert data.record_count == 36
    assert data.components == ("TX", "TY", "ZXX", "ZXY", "ZYX", "ZYY")
    assert [block.record_count for block in data.blocks] == [24, 12]
    assert data.stations[0].local_northing_m == -1.0
    assert data.stations[0].local_easting_m == -2.0


def test_dat_parser_rejects_inconsistent_station_coordinates(tmp_path: Path) -> None:
    with pytest.raises(DatParseError, match="inconsistent coordinates"):
        parse_dat(write_dat(tmp_path, inconsistent_station=True))


def test_similarity_georeference_recovers_known_utm_translation(tmp_path: Path) -> None:
    result = fit_station_georeference(parse_dat(write_dat(tmp_path)))

    assert result.utm_epsg == 32645
    assert result.scale == pytest.approx(1.0, abs=2e-5)
    assert result.rotation_deg == pytest.approx(0.0, abs=0.001)
    assert result.translation_easting_m == pytest.approx(500000.0, abs=0.1)
    assert result.translation_northing_m == pytest.approx(3500000.0, abs=0.1)
    assert float(np.max(result.residuals_m)) < 0.001


def test_core_detection_uses_contiguous_minimum_width_region(tmp_path: Path) -> None:
    model = parse_rho(write_rho(tmp_path))
    core = detect_core_region(model)

    assert (core.northing.start_index, core.northing.stop_index) == (1, 3)
    assert (core.easting.start_index, core.easting.stop_index) == (1, 4)
    assert core.horizontal_cell_count == 6
    assert core.northing.cell_width_m == 2.0
    assert core.easting.cell_width_m == 3.0


def test_pair_validation_reports_layers_and_wgs84_geojson(tmp_path: Path) -> None:
    result = validate_rho_dat(
        parse_rho(write_rho(tmp_path)),
        parse_dat(write_dat(tmp_path)),
    )

    assert result.stations_in_model == 3
    assert result.stations_in_core == 3
    assert len(layer_change_statistics(result.model, result.core)) == 3
    geojson = result.geojson()
    assert geojson["type"] == "FeatureCollection"
    assert len(geojson["features"]) == 4
    assert geojson["features"][-1]["geometry"]["type"] == "Polygon"

from pathlib import Path

from fastapi.testclient import TestClient
from pyproj import Transformer

from mt3d_backend.api import create_app
from mt3d_backend.model_session import ModelSession


def _write_rho(
    path: Path,
    depth_widths: tuple[float, float, float] = (100, 200, 300),
) -> Path:
    values = " ".join(str(value) for value in range(1, 61))
    path.write_text(
        "\n".join(
            [
                "# synthetic API model",
                "4 5 3 0 LINEAR",
                "10 2 2 10",
                "10 3 3 3 10",
                " ".join(str(value) for value in depth_widths),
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


def _write_dat(path: Path, outside_model: bool = False) -> Path:
    local_points = [(-1.0, -2.0), (1.0, 0.0), (0.5, 100.0 if outside_model else 2.0)]
    inverse = Transformer.from_crs(32645, 4326, always_xy=True)
    stations: list[tuple[str, float, float, float, float]] = []
    for name, (northing, easting) in zip(("A", "B", "C"), local_points, strict=True):
        longitude, latitude = inverse.transform(500000.0 + easting, 3500000.0 + northing)
        stations.append((name, latitude, longitude, northing, easting))

    lines = [
        "# synthetic API data",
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
        for station in stations:
            for component in ("TX", "TY"):
                lines.append(_record(period, *station, component))
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def _files(rho_path: Path, dat_path: Path) -> dict[str, tuple[str, bytes, str]]:
    return {
        "rho_file": ("names-do-not-have-to-match.bin", rho_path.read_bytes(), "application/octet-stream"),
        "dat_file": ("different-user-name.txt", dat_path.read_bytes(), "text/plain"),
    }


def test_health_and_empty_current_model() -> None:
    with TestClient(create_app(ModelSession())) as client:
        assert client.get("/api/health").json() == {
            "status": "ok",
            "service": "mt3d-backend",
            "active_model": False,
        }
        assert client.get("/api/models/current").json() == {
            "status": "empty",
            "model": None,
        }
        for path in (
            "/api/models/current/stations",
            "/api/models/current/surface-grid",
            "/api/models/current/faults/builtin",
            "/api/models/current/faults/user",
            "/api/models/current/resistivity-volume?maximum_layer=1",
            "/api/models/current/conductors",
        ):
            response = client.get(path)
            assert response.status_code == 404
            assert response.json()["detail"]["code"] == "no_current_model"


def test_load_requires_both_files(tmp_path: Path) -> None:
    rho_path = _write_rho(tmp_path / "source.rho")
    with TestClient(create_app(ModelSession())) as client:
        response = client.post(
            "/api/models/load",
            files={
                "rho_file": ("source.rho", rho_path.read_bytes(), "text/plain"),
            },
        )

        assert response.status_code == 422
        assert response.json()["detail"]["code"] == "invalid_request"


def test_load_accepts_different_names_and_keeps_current_model(tmp_path: Path) -> None:
    rho_path = _write_rho(tmp_path / "source.rho")
    dat_path = _write_dat(tmp_path / "source.dat")
    with TestClient(create_app(ModelSession())) as client:
        response = client.post("/api/models/load", files=_files(rho_path, dat_path))

        assert response.status_code == 200
        model = response.json()["model"]
        assert model["files"]["rho"]["name"] == "names-do-not-have-to-match.bin"
        assert model["files"]["dat"]["name"] == "different-user-name.txt"
        assert model["grid"]["shape"] == {"depth": 3, "northing": 4, "easting": 5}
        assert model["grid"]["total_cell_count"] == 60
        assert model["grid"]["display_limit"] == {
            "depth_limit_m": 200000.0,
            "maximum_layer_one_based": 3,
            "bottom_depth_m": 600.0,
        }
        assert model["data"]["station_count"] == 3
        assert model["core"]["horizontal_cell_count"] == 6
        assert model["warnings"] == []
        assert client.get("/api/models/current").json()["model"]["id"] == model["id"]
        assert client.get("/api/health").json()["active_model"] is True


def test_spatial_endpoints_return_stations_and_deduplicated_grid_lines(
    tmp_path: Path,
) -> None:
    rho_path = _write_rho(tmp_path / "source.rho")
    dat_path = _write_dat(tmp_path / "source.dat")
    with TestClient(create_app(ModelSession())) as client:
        model_id = client.post(
            "/api/models/load",
            files=_files(rho_path, dat_path),
        ).json()["model"]["id"]

        stations = client.get("/api/models/current/stations").json()
        assert stations["type"] == "FeatureCollection"
        assert stations["model_id"] == model_id
        assert stations["feature_count"] == 3
        assert len(stations["features"]) == 3
        assert stations["features"][0]["geometry"]["type"] == "Point"
        assert stations["features"][0]["properties"]["name"] == "A"
        assert stations["features"][0]["properties"]["local_northing_m"] == -1.0
        assert stations["features"][0]["properties"]["local_easting_m"] == -2.0
        assert stations["features"][0]["properties"]["georeference_residual_m"] < 0.001

        grid = client.get("/api/models/current/surface-grid").json()
        assert grid["type"] == "FeatureCollection"
        assert grid["model_id"] == model_id
        assert grid["cell_counts"] == {"northing": 2, "easting": 3, "total": 6}
        assert grid["line_count"] == 7
        assert len(grid["features"]) == 7
        northing_lines = [
            feature
            for feature in grid["features"]
            if feature["properties"]["edge_axis"] == "northing"
        ]
        easting_lines = [
            feature
            for feature in grid["features"]
            if feature["properties"]["edge_axis"] == "easting"
        ]
        assert len(northing_lines) == 3
        assert len(easting_lines) == 4
        assert all(len(feature["geometry"]["coordinates"]) == 4 for feature in northing_lines)
        assert all(len(feature["geometry"]["coordinates"]) == 3 for feature in easting_lines)
        assert sum(feature["properties"]["outer_boundary"] for feature in grid["features"]) == 4

        faults = client.get("/api/models/current/faults/builtin").json()
        assert faults["type"] == "FeatureCollection"
        assert faults["model_id"] == model_id
        assert faults["source_dataset"] == "HimaTibetMap-1.0"
        assert faults["query_scale_factor"] == 4.0 / 3.0
        assert faults["selection_policy"] == (
            "intersects_query_bbox_return_full_geometry"
        )
        assert faults["source_feature_counts"] == {
            "normal": 132,
            "sinistral": 167,
            "dextral": 82,
        }
        assert faults["feature_count"] == sum(faults["feature_counts"].values())
        assert len(faults["features"]) == faults["feature_count"]

        volume = client.get(
            "/api/models/current/resistivity-volume?maximum_layer=2"
        ).json()
        assert volume["model_id"] == model_id
        assert volume["value_domain"] == "linear"
        assert volume["units"] == "ohm m"
        assert volume["maximum_layer_one_based"] == 2
        assert volume["total_cell_count"] == 12
        assert volume["grid"]["node_shape"] == [3, 4]
        assert volume["grid"]["cell_shape"] == [2, 3]
        assert len(volume["grid"]["node_longitude_deg"]) == 12
        assert len(volume["grid"]["node_latitude_deg"]) == 12
        assert len(volume["layers"]) == 2
        assert volume["layers"][0]["top_depth_m"] == 0.0
        assert volume["layers"][0]["bottom_depth_m"] == 100.0
        assert volume["layers"][0]["resistivity_ohm_m"] == [7.0, 11.0, 15.0, 6.0, 10.0, 14.0]
        assert volume["layers"][1]["resistivity_ohm_m"] == [27.0, 31.0, 35.0, 26.0, 30.0, 34.0]

        conductors = client.get("/api/models/current/conductors").json()
        assert conductors["model_id"] == model_id
        assert conductors["status"] == "provisional_candidate_analysis"
        assert conductors["mask_status"] == "core_region_only"
        assert conductors["parameters"] == {
            "core_threshold_ohm_m": 10.0,
            "envelope_threshold_ohm_m": 30.0,
            "connectivity": "face_6",
            "minimum_cell_count": 300,
            "minimum_core_cell_count": 20,
            "minimum_layer_count": 5,
            "minimum_volume_m3": 100000000000.0,
        }

        invalid_volume = client.get(
            "/api/models/current/resistivity-volume?maximum_layer=4"
        )
        assert invalid_volume.status_code == 422
        assert invalid_volume.json()["detail"]["code"] == "invalid_layer_range"


def test_volume_strictly_excludes_layers_crossing_200_km(tmp_path: Path) -> None:
    rho_path = _write_rho(
        tmp_path / "deep.rho",
        depth_widths=(100_000, 100_000, 100_000),
    )
    dat_path = _write_dat(tmp_path / "source.dat")
    with TestClient(create_app(ModelSession())) as client:
        model = client.post(
            "/api/models/load",
            files=_files(rho_path, dat_path),
        ).json()["model"]

        assert model["grid"]["display_limit"] == {
            "depth_limit_m": 200000.0,
            "maximum_layer_one_based": 2,
            "bottom_depth_m": 200000.0,
        }
        assert client.get(
            "/api/models/current/resistivity-volume?maximum_layer=2"
        ).status_code == 200
        rejected = client.get(
            "/api/models/current/resistivity-volume?maximum_layer=3"
        )
        assert rejected.status_code == 422
        assert rejected.json()["detail"]["code"] == "invalid_layer_range"
        assert "200 km" in rejected.json()["detail"]["message"]


def test_failed_load_does_not_replace_previous_model(tmp_path: Path) -> None:
    rho_path = _write_rho(tmp_path / "source.rho")
    dat_path = _write_dat(tmp_path / "source.dat")
    with TestClient(create_app(ModelSession())) as client:
        first = client.post("/api/models/load", files=_files(rho_path, dat_path)).json()["model"]
        invalid_files = _files(rho_path, dat_path)
        invalid_files["rho_file"] = ("broken.rho", b"not a model", "text/plain")

        failed = client.post("/api/models/load", files=invalid_files)

        assert failed.status_code == 422
        assert failed.json()["detail"]["code"] == "invalid_rho"
        assert client.get("/api/models/current").json()["model"]["id"] == first["id"]


def test_outside_station_warns_but_still_loads(tmp_path: Path) -> None:
    rho_path = _write_rho(tmp_path / "source.rho")
    dat_path = _write_dat(tmp_path / "outside.dat", outside_model=True)
    with TestClient(create_app(ModelSession())) as client:
        response = client.post("/api/models/load", files=_files(rho_path, dat_path))

        assert response.status_code == 200
        model = response.json()["model"]
        assert model["station_coverage"]["outside_full_model"] == 1
        assert {warning["code"] for warning in model["warnings"]} >= {
            "stations_outside_full_model",
            "stations_outside_core",
        }


def test_successful_reload_replaces_model_and_clear_removes_it(tmp_path: Path) -> None:
    rho_path = _write_rho(tmp_path / "source.rho")
    dat_path = _write_dat(tmp_path / "source.dat")
    with TestClient(create_app(ModelSession())) as client:
        first_id = client.post("/api/models/load", files=_files(rho_path, dat_path)).json()["model"]["id"]
        second_id = client.post("/api/models/load", files=_files(rho_path, dat_path)).json()["model"]["id"]

        assert second_id != first_id
        assert client.delete("/api/models/current").json() == {
            "status": "cleared",
            "had_model": True,
        }
        assert client.get("/api/models/current").json()["status"] == "empty"
        assert client.delete("/api/models/current").json()["had_model"] is False

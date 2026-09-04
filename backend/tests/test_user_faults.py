from pathlib import Path

import pytest
import shapefile
from fastapi.testclient import TestClient
from pyproj import CRS, Transformer

from mt3d_backend.api import create_app
from mt3d_backend.model_session import ModelSession


def _write_rho(path: Path) -> Path:
    values = " ".join(str(value) for value in range(1, 61))
    path.write_text(
        "\n".join(
            [
                "# synthetic user-fault API model",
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


def _write_dat(path: Path) -> Path:
    local_points = [(-1.0, -2.0), (1.0, 0.0), (0.5, 2.0)]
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


def _model_files(rho_path: Path, dat_path: Path) -> dict[str, tuple[str, bytes, str]]:
    return {
        "rho_file": ("model.rho", rho_path.read_bytes(), "application/octet-stream"),
        "dat_file": ("model.dat", dat_path.read_bytes(), "text/plain"),
    }


def _write_fault_group(
    directory: Path,
    *,
    stem: str = "GCF",
    crs: CRS | None = None,
    include_cpg: bool = True,
    include_name: bool = False,
    writer_encoding: str = "utf-8",
    primary_name: str = "Main fault",
) -> dict[str, Path]:
    source_crs = crs or CRS.from_epsg(4326)
    centre_longitude, centre_latitude = Transformer.from_crs(
        32645, 4326, always_xy=True
    ).transform(500000.0, 3500000.0)
    to_source = Transformer.from_crs(4326, source_crs, always_xy=True)

    def transform_part(points: list[tuple[float, float]]) -> list[list[float]]:
        return [list(to_source.transform(longitude, latitude)) for longitude, latitude in points]

    crossing = transform_part(
        [
            (centre_longitude - 0.001, centre_latitude),
            (centre_longitude + 0.001, centre_latitude),
        ]
    )
    nearby = transform_part(
        [
            (centre_longitude, centre_latitude - 0.001),
            (centre_longitude, centre_latitude + 0.001),
        ]
    )
    distant = transform_part(
        [
            (centre_longitude + 1.0, centre_latitude + 1.0),
            (centre_longitude + 1.1, centre_latitude + 1.1),
        ]
    )

    base = directory / stem
    with shapefile.Writer(
        str(base),
        shapeType=shapefile.POLYLINE,
        encoding=writer_encoding,
    ) as writer:
        writer.field("Id", "N", decimal=0)
        if include_name:
            writer.field("nAmE", "C", size=40)
        writer.line([crossing])
        if include_name:
            writer.record(1, primary_name)
        else:
            writer.record(1)
        writer.line([nearby, distant])
        if include_name:
            writer.record(2, "")
        else:
            writer.record(2)

    paths = {extension: base.with_suffix(extension) for extension in (".shp", ".shx", ".dbf")}
    paths[".prj"] = base.with_suffix(".prj")
    paths[".prj"].write_text(source_crs.to_wkt(version="WKT1_ESRI"), encoding="utf-8")
    if include_cpg:
        paths[".cpg"] = base.with_suffix(".cpg")
        paths[".cpg"].write_text("UTF-8", encoding="utf-8")
    return paths


def _fault_files(
    paths: dict[str, Path],
    *,
    missing: str | None = None,
) -> dict[str, tuple[str, bytes, str]]:
    field_names = {
        ".shp": "shp_file",
        ".shx": "shx_file",
        ".dbf": "dbf_file",
        ".prj": "prj_file",
        ".cpg": "cpg_file",
    }
    return {
        field_names[extension]: (path.name, path.read_bytes(), "application/octet-stream")
        for extension, path in paths.items()
        if extension != missing
    }


def _load_model(client: TestClient, tmp_path: Path) -> str:
    rho_path = _write_rho(tmp_path / "model.rho")
    dat_path = _write_dat(tmp_path / "model.dat")
    response = client.post("/api/models/load", files=_model_files(rho_path, dat_path))
    assert response.status_code == 200
    return response.json()["model"]["id"]


def test_user_fault_import_supports_multipart_and_full_geometry(tmp_path: Path) -> None:
    paths = _write_fault_group(tmp_path, include_name=True)
    with TestClient(create_app(ModelSession())) as client:
        model_id = _load_model(client, tmp_path)
        response = client.post(
            "/api/models/current/faults/user",
            files=_fault_files(paths),
        )

        assert response.status_code == 200
        state = response.json()
        assert state["status"] == "loaded"
        assert state["model_id"] == model_id
        layer = state["layer"]
        assert layer["source_dataset_name"] == "GCF"
        assert layer["source_crs_authority"] == "EPSG:4326"
        assert layer["target_crs"] == "EPSG:4326"
        assert layer["text_encoding"] == "utf-8"
        assert layer["encoding_source"] == "cpg"
        assert layer["name_field"] == "nAmE"
        assert layer["source_feature_count"] == 2
        assert layer["source_geometry_counts"] == {
            "line_string": 1,
            "multi_line_string": 1,
        }
        assert layer["feature_count"] == 2
        assert layer["geometry_counts"] == {
            "line_string": 1,
            "multi_line_string": 1,
        }
        assert layer["features"][0]["properties"]["name"] == "Main fault"
        assert layer["features"][1]["properties"]["name"] == "GCF"
        assert layer["features"][1]["geometry"]["type"] == "MultiLineString"
        assert layer["bbox"][2] > layer["query_bbox"][2]


def test_non_wgs84_input_is_transformed_and_missing_cpg_uses_utf8(tmp_path: Path) -> None:
    paths = _write_fault_group(
        tmp_path,
        crs=CRS.from_epsg(32645),
        include_cpg=False,
    )
    with TestClient(create_app(ModelSession())) as client:
        _load_model(client, tmp_path)
        layer = client.post(
            "/api/models/current/faults/user",
            files=_fault_files(paths),
        ).json()["layer"]

        assert layer["source_crs_authority"] == "EPSG:32645"
        assert layer["encoding_source"] == "utf8_fallback"
        assert layer["feature_count"] == 2
        assert all(
            80.0 < coordinate[0] < 95.0 and 25.0 < coordinate[1] < 40.0
            for feature in layer["features"]
            for part in (
                feature["geometry"]["coordinates"]
                if feature["geometry"]["type"] == "MultiLineString"
                else [feature["geometry"]["coordinates"]]
            )
            for coordinate in part
            if coordinate[0] < 90.0
        )


def test_missing_cpg_reports_a_stable_error_when_utf8_fallback_fails(
    tmp_path: Path,
) -> None:
    paths = _write_fault_group(
        tmp_path,
        include_cpg=False,
        include_name=True,
        writer_encoding="cp1252",
        primary_name="Fállá",
    )
    with TestClient(create_app(ModelSession())) as client:
        _load_model(client, tmp_path)
        response = client.post(
            "/api/models/current/faults/user",
            files=_fault_files(paths),
        )

        assert response.status_code == 422
        assert response.json()["detail"]["code"] == "invalid_shapefile_encoding"
        assert "utf-8" in response.json()["detail"]["message"].lower()


@pytest.mark.parametrize("missing", [".shp", ".shx", ".dbf", ".prj"])
def test_each_required_component_has_a_stable_error(tmp_path: Path, missing: str) -> None:
    paths = _write_fault_group(tmp_path)
    with TestClient(create_app(ModelSession())) as client:
        _load_model(client, tmp_path)
        response = client.post(
            "/api/models/current/faults/user",
            files=_fault_files(paths, missing=missing),
        )

        assert response.status_code == 422
        assert response.json()["detail"]["code"] == "missing_shapefile_component"
        assert missing in response.json()["detail"]["message"]


def test_group_names_must_match_and_import_requires_a_current_model(tmp_path: Path) -> None:
    paths = _write_fault_group(tmp_path)
    files = _fault_files(paths)
    original_dbf = files["dbf_file"]
    files["dbf_file"] = ("Other.dbf", original_dbf[1], original_dbf[2])
    with TestClient(create_app(ModelSession())) as client:
        no_model = client.post(
            "/api/models/current/faults/user",
            files=_fault_files(paths),
        )
        assert no_model.status_code == 404
        assert no_model.json()["detail"]["code"] == "no_current_model"

        _load_model(client, tmp_path)
        mismatch = client.post("/api/models/current/faults/user", files=files)
        assert mismatch.status_code == 422
        assert mismatch.json()["detail"]["code"] == "invalid_shapefile_group"


def test_failed_import_preserves_old_layer_and_successful_model_reload_clears_it(
    tmp_path: Path,
) -> None:
    paths = _write_fault_group(tmp_path)
    with TestClient(create_app(ModelSession())) as client:
        first_model_id = _load_model(client, tmp_path)
        loaded = client.post(
            "/api/models/current/faults/user",
            files=_fault_files(paths),
        ).json()["layer"]

        broken_files = _fault_files(paths)
        broken_files["prj_file"] = ("GCF.prj", b"not a coordinate system", "text/plain")
        failed = client.post(
            "/api/models/current/faults/user",
            files=broken_files,
        )
        assert failed.status_code == 422
        assert failed.json()["detail"]["code"] == "invalid_shapefile_crs"
        preserved = client.get("/api/models/current/faults/user").json()
        assert preserved["status"] == "loaded"
        assert preserved["layer"]["feature_count"] == loaded["feature_count"]

        replacement_paths = _write_fault_group(tmp_path, stem="Replacement")
        replacement = client.post(
            "/api/models/current/faults/user",
            files=_fault_files(replacement_paths),
        )
        assert replacement.status_code == 200
        assert replacement.json()["layer"]["source_dataset_name"] == "Replacement"

        invalid_model_files = _model_files(tmp_path / "model.rho", tmp_path / "model.dat")
        invalid_model_files["rho_file"] = ("broken.rho", b"not a model", "text/plain")
        assert client.post("/api/models/load", files=invalid_model_files).status_code == 422
        preserved_after_model_failure = client.get("/api/models/current/faults/user").json()
        assert preserved_after_model_failure["status"] == "loaded"
        assert preserved_after_model_failure["layer"]["source_dataset_name"] == "Replacement"
        assert client.get("/api/models/current").json()["model"]["id"] == first_model_id

        second_model_id = _load_model(client, tmp_path)
        assert second_model_id != first_model_id
        cleared_state = client.get("/api/models/current/faults/user").json()
        assert cleared_state == {
            "status": "empty",
            "model_id": second_model_id,
            "layer": None,
        }


def test_user_fault_layer_can_be_cleared_without_clearing_model(tmp_path: Path) -> None:
    paths = _write_fault_group(tmp_path)
    with TestClient(create_app(ModelSession())) as client:
        model_id = _load_model(client, tmp_path)
        client.post("/api/models/current/faults/user", files=_fault_files(paths))

        response = client.delete("/api/models/current/faults/user")

        assert response.json() == {
            "status": "cleared",
            "model_id": model_id,
            "had_user_faults": True,
        }
        assert client.get("/api/models/current").json()["status"] == "loaded"
        assert client.get("/api/models/current/faults/user").json()["status"] == "empty"

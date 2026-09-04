from mt3d_backend.built_in_faults import (
    BUILT_IN_FAULT_QUERY_SCALE_FACTOR,
    build_builtin_fault_layer,
    expand_bbox,
    line_string_intersects_bbox,
    load_builtin_fault_records,
)


CURRENT_MODEL_CORE_BBOX = (
    85.493444,
    30.433527,
    89.548744,
    32.514153,
)


def test_expand_bbox_uses_the_agreed_four_thirds_scale() -> None:
    expanded = expand_bbox((0.0, 0.0, 3.0, 6.0))

    assert BUILT_IN_FAULT_QUERY_SCALE_FACTOR == 4.0 / 3.0
    assert expanded == (-0.5, -1.0, 3.5, 7.0)


def test_line_intersection_includes_crossing_segments_with_outside_endpoints() -> None:
    query_bbox = (0.0, 0.0, 1.0, 1.0)

    assert line_string_intersects_bbox(((-1.0, 0.5), (2.0, 0.5)), query_bbox)
    assert line_string_intersects_bbox(((0.5, -1.0), (0.5, 2.0)), query_bbox)
    assert not line_string_intersects_bbox(((-2.0, -2.0), (-1.0, -1.0)), query_bbox)


def test_packaged_fault_snapshot_has_confirmed_counts_and_categories() -> None:
    records = load_builtin_fault_records()

    assert len(records) == 381
    assert sum(record.category == "normal" for record in records) == 132
    assert sum(record.category == "sinistral" for record in records) == 167
    assert sum(record.category == "dextral" for record in records) == 82
    assert all(len(record.coordinates) >= 2 for record in records)


def test_current_model_bbox_selects_full_intersecting_fault_geometries() -> None:
    layer = build_builtin_fault_layer("known-model", CURRENT_MODEL_CORE_BBOX)

    assert layer.model_id == "known-model"
    assert layer.selection_policy == "intersects_query_bbox_return_full_geometry"
    assert layer.query_bbox == (
        84.81756066666667,
        30.086756000000005,
        90.22462733333334,
        32.860924000000004,
    )
    assert layer.source_feature_counts.model_dump() == {
        "normal": 132,
        "sinistral": 167,
        "dextral": 82,
    }
    assert layer.feature_counts.model_dump() == {
        "normal": 28,
        "sinistral": 10,
        "dextral": 8,
    }
    assert layer.feature_count == 46
    assert len(layer.features) == 46
    assert layer.bbox is not None
    assert layer.bbox[0] < layer.query_bbox[0]
    assert layer.bbox[1] < layer.query_bbox[1]
    assert layer.bbox[2] > layer.query_bbox[2]
    assert layer.bbox[3] > layer.query_bbox[3]
    assert all(
        line_string_intersects_bbox(feature.geometry.coordinates, layer.query_bbox)
        for feature in layer.features
    )
    assert any(
        longitude < layer.query_bbox[0]
        or longitude > layer.query_bbox[2]
        or latitude < layer.query_bbox[1]
        or latitude > layer.query_bbox[3]
        for feature in layer.features
        for longitude, latitude in feature.geometry.coordinates
    )
    assert {
        feature.properties.name
        for feature in layer.features
        if feature.properties.name
    } == {"Gyaring Co Fault", "Riganpei Co Fault"}


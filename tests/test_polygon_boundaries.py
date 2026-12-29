"""Synthetic metre-scale controls for duplicate and overlap classification."""
import geopandas as gpd
import pytest
from shapely.geometry import box

from geoqa.checks.geometry_checks import run_geometry_checks


@pytest.mark.parametrize("offset, expected", [
    (0, {"DUPLICATE_GEOMETRY"}),
    (9.99, {"OVERLAPPING_POLYGONS"}),
    (10, set()),   # a shared edge has zero area
    (10.01, set()),
])
def test_polygon_pair(offset, expected):
    frame = gpd.GeoDataFrame(
        {"feature_id": ["A", "B"]},
        geometry=[box(0, 0, 10, 10), box(offset, 0, offset + 10, 10)],
        crs="EPSG:26917",
    )
    codes = {issue.issue_code for issue in run_geometry_checks(frame)}
    assert codes & {"DUPLICATE_GEOMETRY", "OVERLAPPING_POLYGONS"} == expected

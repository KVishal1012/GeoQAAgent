"""Offline regression controls. Run from the root with python -m evaluate_geoqa."""
import json
import time
import tracemalloc
from statistics import median

import geopandas as gpd
from shapely.geometry import Point, Polygon, box

from geoqa.checks.geometry_checks import run_geometry_checks
from geoqa.reliability.hallucination_monitor import monitor_report_grounding


def metrics(expected, actual):
    tp = len(expected & actual)
    fp = len(actual - expected)
    fn = len(expected - actual)
    return dict(tp=tp, fp=fp, fn=fn,
                precision=tp / (tp + fp) if tp + fp else None,
                recall=tp / (tp + fn) if tp + fn else None,
                f1=2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None)


def geometry_controls():
    square = box(0, 0, 10, 10)
    cases = {
        "duplicate": ([square, square], "DUPLICATE_GEOMETRY"),
        "partial": ([square, box(9.99, 0, 20, 10)], "OVERLAPPING_POLYGONS"),
        "touch": ([square, box(10, 0, 20, 10)], None),
        "apart": ([square, box(11, 0, 21, 10)], None),
        "nested": ([square, box(1, 1, 2, 2)], None),
        "empty": ([Point()], "EMPTY_GEOMETRY"),
        "missing": ([None], "NULL_GEOMETRY"),
        "invalid": ([Polygon([(0, 0), (2, 2), (0, 2), (2, 0)])], "INVALID_GEOMETRY"),
    }
    expected = {(name, code) for name, (_, code) in cases.items() if code}
    scope = {code for _, code in expected}
    actual = set()
    for name, (shapes, _) in cases.items():
        frame = gpd.GeoDataFrame(geometry=shapes, crs="EPSG:26917")
        actual.update((name, issue.issue_code) for issue in run_geometry_checks(frame)
                      if issue.issue_code in scope)
    return dict(cases=len(cases), differences=sorted(expected ^ actual), **metrics(expected, actual))


def report_controls():
    summary = {"dataset": {"feature_count": 50, "crs": "EPSG:4326"},
               "readiness": {"band": "ready", "score": 100}}
    record = {"enabled_checks": ["crs_checks"], "issue_counts": {"low": 0, "medium": 0, "high": 0}}
    claims = {"The dataset contains 50 features.": True,
              "The dataset contains 999 features.": False,
              "The dataset contains 51 features.": False,
              "The dataset contains 49 features.": False}
    accepted = {s for s in claims if monitor_report_grounding(s, summary, [], record).passed}
    expected = {s for s in claims if claims[s]}
    return dict(cases=len(claims), false_accepts=sorted(accepted - expected),
                false_rejections=sorted(expected - accepted),
                **metrics(set(claims) - expected, set(claims) - accepted))


def profile(size):
    frame = gpd.GeoDataFrame(geometry=[Point(i, i) for i in range(size)], crs="EPSG:26917")
    run_geometry_checks(frame)
    samples = []
    for _ in range(5):
        start = time.perf_counter()
        run_geometry_checks(frame)
        samples.append(time.perf_counter() - start)
    tracemalloc.start()
    try:
        run_geometry_checks(frame)
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    return dict(points=size, median_ms=round(median(samples)*1000, 2),
                points_per_second=round(size/median(samples)), peak_python_bytes=peak)


if __name__ == "__main__":
    geo, reports = geometry_controls(), report_controls()
    print(json.dumps(dict(geometry=geo, report_guard=reports,
                          timing=[profile(n) for n in (100, 1000)]), indent=2))
    if geo["differences"] or reports["false_accepts"] or reports["false_rejections"]:
        raise SystemExit(1)

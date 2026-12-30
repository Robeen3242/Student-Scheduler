"""Audit every feature and optionally regenerate batches after empty-window correction.

No training, prediction, or test-set scoring. Original baseline CSV bytes are kept
before replacement so the initial experiment remains reproducible.
"""
import argparse
from datetime import date, timedelta
import hashlib
import json
from pathlib import Path
import shutil

import numpy as np
import pandas as pd

from .. import features as ft
from .. import batches as pipeline
from ..paths import BATCHES_DIR, REPORTS_DIR, SNAPSHOT_DIR

ZERO_FEATURES = {"avgppt7", "max_priority7", "course_priority_load7"}
FEATURES = [name for name in pipeline.SEMESTER_GAP_DEFAULTS if name != "burnout"]


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_boundaries():
    """Check causal short history, inclusive task windows and missing-data meaning."""
    today = date(2024, 1, 8)
    ratings = pd.DataFrame({
        "date": [today - timedelta(days=2), today, today + timedelta(days=1)],
        **{name: [2.0, 8.0, 100.0] for name in
           ["stress", "energy", "mood", "burnout", "sleep", "time_spent"]},
    })
    for feature in ratings.columns.drop("date"):
        for days in [3, 7]:
            first = ratings.iloc[[1, 2]]
            assert ft.getWeightedMovingAverage(feature, today, days, first) == 8
            expected = ((days - 2) * 2 + days * 8) / ((days - 2) + days)
            assert np.isclose(ft.getWeightedMovingAverage(feature, today, days, ratings), expected)
    assert ft.getBurnout(today, ratings) == 8
    assert ft.getBurnout(today + timedelta(days=5), ratings) is None

    tasks = pd.DataFrame({
        "date_due": [today - timedelta(days=1), today, today + timedelta(days=3),
                     today + timedelta(days=7), today + timedelta(days=8), today],
        "priority": [99, 2, 4, 6, 99, 99],
        "exam": [False, False, False, True, True, False],
        "isCancelled": [False, False, False, False, False, True],
        "courseId": ["A", "A", "B", "C", "C", "A"],
    })
    assert ft.countUpcomingTasks(today, 3, tasks) == 2
    assert ft.countUpcomingTasks(today, 7, tasks) == 2
    assert ft.countUpcomingTasks(today, 3, tasks, exam=True) == 0
    assert ft.countUpcomingTasks(today, 7, tasks, exam=True) == 1
    assert ft.daysUntilNextExam(today, tasks) == 7
    exam_today = tasks.iloc[[3]].copy()
    exam_today["date_due"] = today
    assert ft.daysUntilNextExam(today, exam_today) == 0
    assert ft.getPrioritySum(today, 7, tasks) == 12
    assert ft.getAveragePriority(today, 7, tasks) == 4
    assert ft.getMaxPriority(today, 7, tasks) == 6
    assert ft.getCourseCount(tasks) == 3
    assert ft.getCourseCountInWindow(today, 7, tasks) == 3
    assert ft.getCoursePriorityLoad(today, 7, tasks) == 12
    # Both an empty file and a populated file with nothing upcoming mean no load.
    for empty_window in [tasks.iloc[:0], tasks.iloc[[0]]]:
        assert ft.countUpcomingTasks(today, 7, empty_window) == 0
        assert ft.countUpcomingTasks(today, 7, empty_window, exam=True) == 0
        assert ft.daysUntilNextExam(today, empty_window) == -1
        assert ft.getPrioritySum(today, 7, empty_window) == 0
        assert ft.getAveragePriority(today, 7, empty_window) == 0
        assert ft.getMaxPriority(today, 7, empty_window) == 0
        assert ft.getCourseCountInWindow(today, 7, empty_window) == 0
        assert ft.getCoursePriorityLoad(today, 7, empty_window) == 0
    unknown = tasks.iloc[[1]].copy()
    unknown["priority"] = "unknown"
    assert ft.getAveragePriority(today, 7, unknown) is None
    assert ft.getMaxPriority(today, 7, unknown) is None
    assert ft.getCoursePriorityLoad(today, 7, unknown) is None
    invalid = pd.DataFrame([pipeline.SEMESTER_GAP_DEFAULTS], index=[today])
    invalid.loc[today, "avgppt7"] = np.nan
    try:
        pipeline.validateBatchFeatures(invalid, "boundary-check")
    except ValueError:
        pass
    else:
        raise AssertionError("Unexpected missing input must block batch export")
    return "Passed: all 23 feature formulas/boundaries, no-history averages, empty/invalid task windows, and export rejection"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Snapshot initial inputs and replace saved batches")
    parser.add_argument("--output", type=Path, default=REPORTS_DIR / "feature_missingness_audit.json",
                        help="Audit report destination; use a new path to preserve an earlier report")
    args = parser.parse_args()
    boundary_result = check_boundaries()
    semesters = pipeline.loadAllSemesters()
    for name, (ratings, tasks) in semesters.items():
        dates = pd.to_datetime(ratings.date)
        assert dates.is_monotonic_increasing and dates.is_unique, name
        assert pd.to_datetime(tasks.date_due, errors="coerce").notna().all(), name
        assert pd.to_numeric(tasks.priority, errors="coerce").notna().all(), name
        assert tasks.courseId.notna().all() and tasks.courseId.astype(str).str.strip().ne("").all(), name
    tasks_by_date = {
        pd.Timestamp(day): tasks
        for ratings, tasks in semesters.values()
        for day in ratings.date
    }
    processed = {name: pipeline.processSemesterData(name, pair) for name, pair in semesters.items()}
    groups = {"heap": pipeline.generateHeap(processed), "stack": pipeline.generateStack(processed)}
    report = {"boundary_checks": boundary_result, "features": FEATURES, "batches": []}
    total_filled = 0
    # Validate and compare every file before any CSV replacement.
    for kind, batches in groups.items():
        for number, batch in enumerate(batches, 1):
            name = f"{kind}_batch_{number}.csv"
            original = (SNAPSHOT_DIR if SNAPSHOT_DIR.exists() else BATCHES_DIR) / name
            before = pd.read_csv(original, index_col="date", parse_dates=["date"])
            before.index = before.index.astype("datetime64[ns]")
            after = pd.DataFrame.from_dict(batch, orient="index").sort_index()
            after.index = pd.to_datetime(after.index).astype("datetime64[ns]")
            after.index.name = "date"
            pipeline.validateBatchFeatures(after, name)
            pd.testing.assert_index_equal(before.index, after.index)
            assert list(before.columns) == list(after.columns), name
            filled = []
            for column in before.columns:
                unchanged = np.isclose(before[column], after[column], rtol=1e-12, atol=1e-12, equal_nan=True)
                for day in before.index[~unchanged]:
                    assert column in ZERO_FEATURES, (name, column, day)
                    assert pd.isna(before.loc[day, column]) and after.loc[day, column] == 0
                    assert ft._active_task_window(tasks_by_date[day], day, 7).empty, (name, day)
                    filled.append({"date": day.date().isoformat(), "feature": column, "from": "NaN", "to": 0})
            # Labels, dates, feature schema and all nonmissing values must match.
            pd.testing.assert_series_equal(before.burnout, after.burnout, check_dtype=False)
            total_filled += len(filled)
            report["batches"].append({
                "file": name, "rows": len(before), "baseline_sha256": sha256(original),
                "missing_before": before[FEATURES].isna().sum().to_dict(),
                "missing_after": after[FEATURES].isna().sum().to_dict(),
                "filled_cells": filled,
            })
    if args.apply:
        SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
        for item in report["batches"]:
            target = SNAPSHOT_DIR / item["file"]
            current = BATCHES_DIR / item["file"]
            if not target.exists():
                shutil.copy2(current, target)
            assert sha256(target) == item["baseline_sha256"]
        for kind, batches in groups.items():
            pipeline.saveBatches(batches, f"{kind}_batch")
        for item in report["batches"]:
            item["corrected_sha256"] = sha256(BATCHES_DIR / item["file"])
    report["applied"] = args.apply
    report["total_filled_cells_vs_initial_baseline"] = total_filled
    output = args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(boundary_result)
    print(f"Verified {len(FEATURES)} features across {len(report['batches'])} batches; {total_filled} NaN-to-zero cells vs initial baseline.")
    print(f"Applied={args.apply}; audit={output}; baseline snapshot={SNAPSHOT_DIR}")


if __name__ == "__main__":
    main()

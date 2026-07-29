"""Reconciliação da página Qualidade dos dados."""

from __future__ import annotations

from io import BytesIO

import pandas as pd
import pytest

from ecommerce_analytics.dashboard.formatting import dataframe_to_csv
from ecommerce_analytics.dashboard.quality import (
    filter_quality_frames,
    quality_history,
    quality_metrics,
)
from ecommerce_analytics.quality.rules import run_quality_checks_detailed


@pytest.fixture
def quality_frames() -> tuple[pd.DataFrame, pd.DataFrame]:
    rules = pd.DataFrame(
        {
            "run_id": ["R1", "R1", "R1", "R2"],
            "rule_id": ["A", "B", "C", "A"],
            "rule_name": ["Regra A", "Regra B", "Regra C", "Regra A"],
            "table_name": ["orders", "orders", "customers", "orders"],
            "severity": ["error", "warning", "info", "error"],
            "status": ["failed", "failed", "passed", "passed"],
            "occurrence_count": [2, 1, 0, 0],
            "run_at": pd.to_datetime(
                ["2026-01-01", "2026-01-01", "2026-01-01", "2026-02-01"],
                utc=True,
            ),
        }
    )
    occurrences = pd.DataFrame(
        {
            "occurrence_id": ["O1", "O2", "O3"],
            "run_id": ["R1", "R1", "R1"],
            "rule_code": ["A", "A", "B"],
            "rule_name": ["Regra A", "Regra A", "Regra B"],
            "severity": ["error", "error", "warning"],
            "entity": ["orders", "orders", "orders"],
            "record_id": ["P1", "P1", "P2"],
            "column_name": ["status", "total", "status"],
            "observed_value": ["x", "-1", "y"],
            "message": ["m1", "m2", "m3"],
            "action_taken": ["Enviado para quarentena", "Sinalizado", "Sinalizado"],
            "quarantined_flag": [True, True, False],
            "detected_at": pd.to_datetime(["2026-01-01", "2026-01-01", "2026-01-01"], utc=True),
        }
    )
    return rules, occurrences


def test_metrics_reconcile_occurrences_records_and_quarantine(
    quality_frames: tuple[pd.DataFrame, pd.DataFrame],
) -> None:
    rules, occurrences = quality_frames
    metrics = quality_metrics(rules.query("run_id == 'R1'"), occurrences)
    assert metrics.rules_executed == 3
    assert metrics.rules_passed == 1
    assert metrics.rules_failed == 2
    assert metrics.rule_approval_rate == pytest.approx(1 / 3)
    assert metrics.occurrences == 3
    assert metrics.unique_affected_records == 2
    assert metrics.records_with_multiple_occurrences == 1
    assert metrics.quarantined_records == 1
    assert metrics.non_quarantined_records == 1
    assert metrics.occurrences_per_affected_record == 1.5


def test_filters_apply_to_rules_occurrences_and_download(
    quality_frames: tuple[pd.DataFrame, pd.DataFrame],
) -> None:
    rules, occurrences = quality_frames
    filtered_rules, filtered_occurrences = filter_quality_frames(
        rules,
        occurrences,
        run_ids=["R1"],
        severities=["error"],
        entities=["orders"],
        rule_codes=["A"],
        statuses=["failed"],
        quarantined=True,
        start_date=pd.Timestamp("2026-01-01", tz="UTC"),
        end_date=pd.Timestamp("2026-01-01", tz="UTC"),
    )
    assert filtered_rules["rule_id"].tolist() == ["A"]
    assert filtered_occurrences["occurrence_id"].tolist() == ["O1", "O2"]
    exported = pd.read_csv(BytesIO(dataframe_to_csv(filtered_occurrences)), sep=";")
    assert exported["occurrence_id"].tolist() == ["O1", "O2"]
    assert exported["run_id"].eq("R1").all()


def test_history_separates_runs(quality_frames: tuple[pd.DataFrame, pd.DataFrame]) -> None:
    rules, occurrences = quality_frames
    history = quality_history(rules, occurrences)
    assert history["run_id"].tolist() == ["R1", "R2"]
    assert history["occurrences"].tolist() == [3, 0]
    assert history["rule_approval_rate"].tolist() == pytest.approx([1 / 3, 1.0])


def test_detailed_quality_has_one_unique_row_per_occurrence(
    raw_tables: dict[str, pd.DataFrame],
) -> None:
    rules, occurrences = run_quality_checks_detailed(raw_tables)
    assert len(occurrences) == rules["occurrence_count"].sum()
    assert occurrences["occurrence_id"].is_unique
    assert (
        occurrences[
            [
                "rule_code",
                "record_id",
                "severity",
                "entity",
                "column_name",
                "message",
                "detected_at",
            ]
        ]
        .notna()
        .all()
        .all()
    )
    assert set(occurrences["severity"]) <= {"info", "warning", "error", "critical"}


def test_indicators_are_non_negative_and_finite(
    quality_frames: tuple[pd.DataFrame, pd.DataFrame],
) -> None:
    metrics = quality_metrics(*quality_frames)
    values = [
        metrics.rules_executed,
        metrics.rules_passed,
        metrics.rules_failed,
        metrics.rule_approval_rate,
        metrics.occurrences,
        metrics.unique_affected_records,
        metrics.records_with_multiple_occurrences,
        metrics.quarantined_records,
        metrics.non_quarantined_records,
        metrics.occurrences_per_affected_record,
    ]
    assert all(value is not None and value >= 0 and pd.notna(value) for value in values)

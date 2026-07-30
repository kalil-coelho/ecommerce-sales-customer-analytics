"""Contrato dos históricos técnicos de Qualidade e Pipeline."""

from __future__ import annotations

import pandas as pd
import pytest

from ecommerce_analytics.dashboard.history import (
    HISTORY_DISPLAY_LIMIT,
    HistoryDataError,
    history_axis_label,
    pipeline_tooltip_frame,
    prepare_pipeline_history,
    prepare_quality_history,
    quality_tooltip_frame,
    validate_pipeline_stages,
)


def _pipeline_history(count: int = 3) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "run_id": [f"RUN_{index:02d}" for index in range(count)],
            "started_at": pd.date_range("2026-07-29 18:00", periods=count, freq="17min", tz="UTC"),
            "ended_at": pd.date_range("2026-07-29 18:01", periods=count, freq="17min", tz="UTC"),
            "status": ["success"] * count,
            "duration_seconds": [6.2 + index for index in range(count)],
            "rows_processed": [56_140] * count,
            "rows_rejected": [17] * count,
        }
    )


def _quality_history(count: int = 3) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "run_id": [f"RUN_{index:02d}" for index in range(count)],
            "executed_at": pd.date_range("2026-07-29 18:00", periods=count, freq="17min", tz="UTC"),
            "rules_executed": [110] * count,
            "rules_failed": [29] * count,
            "rule_approval_rate": [81 / 110] * count,
            "occurrences": [30_175] * count,
            "unique_affected_records": [30_096] * count,
            "quarantined_records": [17] * count,
            "run_status": ["success"] * count,
        }
    )


def test_history_has_one_observation_per_run_and_chronological_order() -> None:
    history = _pipeline_history(3).iloc[[2, 0, 1]]

    scope = prepare_pipeline_history(history)

    assert scope.frame["run_id"].tolist() == ["RUN_00", "RUN_01", "RUN_02"]
    assert scope.frame["run_id"].is_unique
    assert scope.frame["axis_label"].tolist() == [
        "29/07 18:00",
        "29/07 18:17",
        "29/07 18:34",
    ]


def test_history_limit_keeps_latest_runs_without_deleting_source() -> None:
    source = _pipeline_history(HISTORY_DISPLAY_LIMIT + 4)

    scope = prepare_pipeline_history(source)

    assert len(source) == HISTORY_DISPLAY_LIMIT + 4
    assert scope.total_runs == HISTORY_DISPLAY_LIMIT + 4
    assert scope.displayed_runs == HISTORY_DISPLAY_LIMIT
    assert scope.frame["run_id"].iloc[0] == "RUN_04"


@pytest.mark.parametrize("preparer", [prepare_pipeline_history, prepare_quality_history])
def test_duplicate_run_id_is_rejected_at_the_history_contract(preparer) -> None:
    timestamp = "started_at" if preparer is prepare_pipeline_history else "executed_at"
    source = pd.DataFrame(
        {
            "run_id": ["RUN_DUP", "RUN_DUP"],
            timestamp: pd.to_datetime(["2026-01-01", "2026-01-02"], utc=True),
        }
    )

    with pytest.raises(HistoryDataError, match="Mais de uma observação"):
        preparer(source)


def test_empty_and_single_run_states_are_safe() -> None:
    empty = prepare_pipeline_history(pd.DataFrame())
    single = prepare_pipeline_history(_pipeline_history(1))

    assert empty.total_runs == empty.displayed_runs == 0
    assert empty.frame.empty
    assert single.total_runs == single.displayed_runs == 1
    assert single.frame["run_id"].tolist() == ["RUN_00"]


def test_null_duration_remains_missing_instead_of_becoming_zero() -> None:
    source = _pipeline_history(1)
    source.loc[0, "duration_seconds"] = None

    scope = prepare_pipeline_history(source)

    assert pd.isna(scope.frame.loc[0, "duration_seconds"])
    assert scope.frame.loc[0, "duration_label"] == "—"


def test_axis_uses_day_and_time_not_only_month_and_year() -> None:
    assert history_axis_label("2026-07-29 18:47:27") == "29/07 18:47"
    assert history_axis_label(None) == "Sem horário"


def test_quality_tooltip_contains_reconciled_pt_br_values() -> None:
    history = prepare_quality_history(_quality_history(1)).frame

    tooltip = quality_tooltip_frame(history).iloc[0]

    assert tooltip.to_dict() == {
        "execution": "RUN_00",
        "started": "29/07/2026 18:00:00",
        "status": "Concluído",
        "rules": "110",
        "failed_rules": "29",
        "occurrences": "30.175",
        "affected_records": "30.096",
        "quarantines": "17",
        "approval_rate": "73,6%",
    }


def test_pipeline_tooltip_preserves_run_status_duration_and_volumes() -> None:
    history = prepare_pipeline_history(_pipeline_history(1)).frame
    history["stages_label"] = "14"
    history["processed_label"] = "56.140"
    history["rejected_label"] = "17"

    tooltip = pipeline_tooltip_frame(history).iloc[0]

    assert tooltip.to_dict() == {
        "execution": "RUN_00",
        "started": "29/07/2026 18:00:00",
        "duration": "6,2 s",
        "status": "Concluído",
        "stages": "14",
        "processed": "56.140",
        "rejected": "17",
    }


def test_stage_grain_is_unique_and_bound_to_current_run() -> None:
    stages = pd.DataFrame(
        {
            "run_id": ["OLD", "CURRENT", "CURRENT"],
            "stage_name": ["load", "extract", "load"],
            "started_at": pd.to_datetime(
                ["2026-01-01 00:00", "2026-01-02 00:02", "2026-01-02 00:03"], utc=True
            ),
        }
    )

    selected = validate_pipeline_stages(stages, run_id="CURRENT")

    assert selected["run_id"].eq("CURRENT").all()
    assert selected["stage_name"].tolist() == ["extract", "load"]


def test_duplicate_stage_is_rejected_instead_of_summed_in_chart() -> None:
    stages = pd.DataFrame(
        {
            "run_id": ["RUN", "RUN"],
            "stage_name": ["load", "load"],
            "started_at": pd.to_datetime(["2026-01-01", "2026-01-01"], utc=True),
        }
    )

    with pytest.raises(HistoryDataError, match="Etapas duplicadas"):
        validate_pipeline_stages(stages, run_id="RUN")


def test_stage_order_precedes_translated_name_or_timestamp() -> None:
    stages = pd.DataFrame(
        {
            "run_id": ["RUN", "RUN"],
            "stage_name": ["second", "first"],
            "stage_order": [2, 1],
            "started_at": pd.to_datetime(["2026-01-01", "2026-01-02"], utc=True),
        }
    )

    selected = validate_pipeline_stages(stages, run_id="RUN")

    assert selected["stage_name"].tolist() == ["first", "second"]

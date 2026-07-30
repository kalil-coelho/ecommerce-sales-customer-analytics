"""Contratos funcionais da execução atual exibida na página Pipeline."""

from __future__ import annotations

import pandas as pd
import pytest

from ecommerce_analytics.dashboard.formatting import localize_value
from ecommerce_analytics.dashboard.pipeline_page import (
    PipelinePageDataError,
    optional_numeric_value,
    pipeline_timing,
    select_current_pipeline_run,
)


def _runs() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "run_id": ["RUN_A", "RUN_B"],
            "started_at": pd.to_datetime(
                ["2026-07-30 10:00:00Z", "2026-07-30 11:00:00Z"], utc=True
            ),
            "ended_at": pd.to_datetime(
                ["2026-07-30 10:00:10Z", "2026-07-30 11:00:20.6Z"],
                format="mixed",
                utc=True,
            ),
            "status": ["failed", "success"],
            "rows_processed": [100, 56_140],
            "rows_rejected": [2, 17],
        }
    )


def _stages() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "run_id": ["RUN_A", "RUN_B", "RUN_B"],
            "stage_name": ["old", "second", "first"],
            "started_at": pd.to_datetime(
                [
                    "2026-07-30 10:00:01Z",
                    "2026-07-30 11:00:10Z",
                    "2026-07-30 11:00:01Z",
                ],
                utc=True,
            ),
            "finished_at": pd.to_datetime(
                [
                    "2026-07-30 10:00:02Z",
                    "2026-07-30 11:00:20Z",
                    "2026-07-30 11:00:10Z",
                ],
                utc=True,
            ),
            "duration_seconds": [1.0, 10.0, 9.0],
            "status": ["success", "success", "success"],
            "rows_processed": [10, 20, 30],
        }
    )


def test_current_run_selection_is_deterministic_on_timestamp_tie() -> None:
    runs = _runs()
    runs.loc[:, "started_at"] = pd.Timestamp("2026-07-30 11:00:00Z")

    current = select_current_pipeline_run(runs, _stages())

    assert current.run_id == "RUN_B"
    assert current.summary["run_id"].tolist() == ["RUN_B"]


def test_summary_and_stages_always_use_the_same_run() -> None:
    current = select_current_pipeline_run(_runs(), _stages())

    assert current.summary["run_id"].eq(current.run_id).all()
    assert current.stages["run_id"].eq(current.run_id).all()
    assert current.stages["stage_name"].tolist() == ["first", "second"]


def test_missing_stages_do_not_fall_back_to_another_run() -> None:
    current = select_current_pipeline_run(_runs(), _stages().query("run_id == 'RUN_A'"))

    assert current.run_id == "RUN_B"
    assert current.stages.empty


def test_stage_order_prefers_persisted_sequence() -> None:
    stages = _stages().query("run_id == 'RUN_B'").copy()
    stages["stage_order"] = [1, 2]

    current = select_current_pipeline_run(_runs(), stages)

    assert current.stages["stage_name"].tolist() == ["second", "first"]


def test_duplicate_run_or_stage_is_rejected() -> None:
    duplicate_run = pd.concat([_runs(), _runs().tail(1)], ignore_index=True)
    duplicate_stage = pd.concat([_stages(), _stages().tail(1)], ignore_index=True)

    with pytest.raises(PipelinePageDataError, match="Mais de um resumo"):
        select_current_pipeline_run(duplicate_run, _stages())
    with pytest.raises(PipelinePageDataError, match="Etapas duplicadas"):
        select_current_pipeline_run(_runs(), duplicate_stage)


def test_total_stage_duration_and_overhead_are_reconciled() -> None:
    current = select_current_pipeline_run(_runs(), _stages())

    timing = pipeline_timing(current.summary, current.stages)

    assert timing.total_seconds == pytest.approx(20.6)
    assert timing.stage_seconds == pytest.approx(19.0)
    assert timing.overhead_seconds == pytest.approx(1.6)


def test_incomplete_run_keeps_duration_absent() -> None:
    running = _runs().tail(1).assign(ended_at=pd.NaT, status="running")
    current = select_current_pipeline_run(running, _stages())

    timing = pipeline_timing(current.summary, current.stages)

    assert current.summary["status"].iloc[0] == "running"
    assert timing.finished_at is None
    assert timing.total_seconds is None
    assert timing.stage_seconds == pytest.approx(19)
    assert timing.overhead_seconds is None


def test_failed_status_is_preserved_and_translated_without_inference() -> None:
    failed = _runs().tail(1).assign(status="failed")
    current = select_current_pipeline_run(failed, _stages())

    assert current.summary["status"].iloc[0] == "failed"
    assert localize_value("failed") == "Falhou"
    assert localize_value("running") == "Em execução"
    assert localize_value("partial") == "Parcial"


def test_missing_run_and_single_stage_only_run_are_safe() -> None:
    empty = select_current_pipeline_run(pd.DataFrame(), pd.DataFrame())
    single_stage = select_current_pipeline_run(pd.DataFrame(), _stages().tail(1))

    assert empty.run_id is None
    assert empty.summary.empty and empty.stages.empty
    assert single_stage.run_id == "RUN_B"
    assert single_stage.summary.empty
    assert len(single_stage.stages) == 1


def test_raw_and_rejected_values_preserve_missingness() -> None:
    summary = _runs().tail(1)

    assert optional_numeric_value(summary, "rows_processed") == 56_140
    assert optional_numeric_value(summary, "rows_rejected") == 17
    assert optional_numeric_value(summary.assign(rows_rejected=pd.NA), "rows_rejected") is None
    assert optional_numeric_value(summary, "unknown") is None


def test_stage_volume_missingness_and_visual_translation_are_preserved() -> None:
    stages = _stages().query("run_id == 'RUN_B'").copy()
    stages.loc[stages["stage_name"].eq("second"), "rows_processed"] = pd.NA

    current = select_current_pipeline_run(_runs(), stages)

    assert current.stages["rows_processed"].isna().sum() == 1
    assert localize_value("generate_demo") == "Geração dos dados sintéticos"
    assert localize_value("clean_silver") == "Transformação Silver"

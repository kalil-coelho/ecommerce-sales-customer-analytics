from __future__ import annotations

from datetime import timedelta
from pathlib import Path

import duckdb
import pandas as pd
import pytest

import ecommerce_analytics.pipeline as pipeline_module
from ecommerce_analytics.config import Settings
from ecommerce_analytics.exceptions import DatabaseError
from ecommerce_analytics.pipeline_lifecycle import PipelineRunLifecycle


def _rows(database_path: Path) -> pd.DataFrame:
    with duckdb.connect(str(database_path), read_only=True) as connection:
        return connection.execute("SELECT * FROM fact_pipeline_runs ORDER BY started_at").fetchdf()


def test_running_is_materialized_and_success_updates_the_same_run(tmp_path: Path) -> None:
    database_path = tmp_path / "lifecycle.duckdb"
    started = pd.Timestamp("2026-07-30T12:00:00Z")
    lifecycle = PipelineRunLifecycle(database_path, "RUN_SUCCESS", started)

    lifecycle.start()
    running = _rows(database_path)
    assert len(running) == 1
    assert running.iloc[0]["status"] == "running"
    assert pd.isna(running.iloc[0]["finished_at"])
    assert pd.isna(running.iloc[0]["duration_seconds"])

    lifecycle.finish(
        "success",
        finished_at=started + timedelta(seconds=3),
        rows_processed=42,
        rows_rejected=2,
    )
    finished = _rows(database_path)
    assert len(finished) == 1
    assert finished.iloc[0]["run_id"] == "RUN_SUCCESS"
    assert finished.iloc[0]["status"] == "success"
    assert finished.iloc[0]["duration_seconds"] == 3.0
    assert finished.iloc[0]["rows_processed"] == 42
    assert finished.iloc[0]["rows_rejected"] == 2


def test_failed_transition_is_idempotent_and_history_remains_readable(tmp_path: Path) -> None:
    database_path = tmp_path / "lifecycle.duckdb"
    first_start = pd.Timestamp("2026-07-30T12:00:00Z")
    first = PipelineRunLifecycle(database_path, "RUN_OLD", first_start)
    first.start()
    first.finish("success", finished_at=first_start + timedelta(seconds=1))

    failed_start = first_start + timedelta(minutes=1)
    failed = PipelineRunLifecycle(database_path, "RUN_FAILED", failed_start)
    failed.start()
    failed.finish("failed", finished_at=failed_start + timedelta(seconds=2))
    failed.finish("failed", finished_at=failed_start + timedelta(seconds=2))

    rows = _rows(database_path)
    assert rows[["run_id", "status"]].to_dict("records") == [
        {"run_id": "RUN_OLD", "status": "success"},
        {"run_id": "RUN_FAILED", "status": "failed"},
    ]
    with duckdb.connect(str(database_path), read_only=True) as connection:
        history = connection.execute(
            "SELECT run_id, status FROM vw_pipeline_history ORDER BY started_at"
        ).fetchall()
    assert history == [("RUN_OLD", "success"), ("RUN_FAILED", "failed")]


@pytest.mark.parametrize("failure_point", ["before_stages", "during_stage"])
def test_pipeline_failure_is_persisted_and_original_exception_is_preserved(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    failure_point: str,
) -> None:
    class ControlledFailure(RuntimeError):
        pass

    def fail_body(*args: object, **kwargs: object) -> object:
        raise ControlledFailure(failure_point)

    monkeypatch.setattr(pipeline_module, "_run_pipeline_body", fail_body)
    settings = Settings(project_root=tmp_path)

    with pytest.raises(ControlledFailure, match=failure_point):
        pipeline_module.run_pipeline(settings, create_exports=False)

    rows = _rows(settings.database_path)
    assert len(rows) == 1
    assert rows.iloc[0]["status"] == "failed"
    assert pd.notna(rows.iloc[0]["finished_at"])
    assert rows.iloc[0]["duration_seconds"] >= 0


def test_lifecycle_persistence_failure_does_not_mask_pipeline_exception(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class ControlledFailure(RuntimeError):
        pass

    def fail_body(*args: object, **kwargs: object) -> object:
        raise ControlledFailure("original")

    original_finish = PipelineRunLifecycle.finish

    def fail_finish(self: PipelineRunLifecycle, status: str, **kwargs: object) -> None:
        if status == "failed":
            raise DatabaseError("telemetry unavailable")
        original_finish(self, status, **kwargs)

    monkeypatch.setattr(pipeline_module, "_run_pipeline_body", fail_body)
    monkeypatch.setattr(PipelineRunLifecycle, "finish", fail_finish)

    settings = Settings(project_root=tmp_path)
    with pytest.raises(ControlledFailure, match="original"):
        pipeline_module.run_pipeline(settings, create_exports=False)

    rows = _rows(settings.database_path)
    assert rows.iloc[0]["status"] == "running"


def test_invalid_final_status_is_rejected(tmp_path: Path) -> None:
    lifecycle = PipelineRunLifecycle(
        tmp_path / "lifecycle.duckdb",
        "RUN_INVALID",
        pd.Timestamp("2026-07-30T12:00:00Z"),
    )
    lifecycle.start()
    with pytest.raises(ValueError, match="success ou failed"):
        lifecycle.finish("partial")

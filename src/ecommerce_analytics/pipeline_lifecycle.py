"""Persistência mínima e defensiva do ciclo de vida de uma execução."""

from __future__ import annotations

from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path

import duckdb
import pandas as pd

from ecommerce_analytics.exceptions import DatabaseError
from ecommerce_analytics.loaders.duckdb_loader import connect

_STATUS_VALUES = frozenset({"running", "success", "failed"})


@dataclass(frozen=True, slots=True)
class PipelineRunState:
    run_id: str
    started_at: pd.Timestamp
    finished_at: pd.Timestamp | None
    status: str
    duration_seconds: float | None = None
    rows_processed: int | None = None
    rows_rejected: int | None = None
    quality_rules: int | None = None
    quality_approval_rate: float | None = None

    def __post_init__(self) -> None:
        if not self.run_id.strip():
            raise ValueError("run_id não pode ser vazio.")
        if self.status not in _STATUS_VALUES:
            raise ValueError(f"Status de execução inválido: {self.status}.")


def persist_pipeline_run_state(database_path: Path, state: PipelineRunState) -> None:
    """Faz upsert por run_id em transação curta e independente."""

    connection = connect(database_path)
    try:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS fact_pipeline_runs (
                pipeline_run_key BIGINT,
                run_id VARCHAR,
                started_at TIMESTAMP WITH TIME ZONE,
                finished_at TIMESTAMP WITH TIME ZONE,
                duration_seconds DOUBLE,
                status VARCHAR,
                rows_processed BIGINT,
                rows_rejected BIGINT,
                quality_rules BIGINT,
                quality_approval_rate DOUBLE
            )
            """
        )
        connection.execute("BEGIN TRANSACTION")
        existing_key = connection.execute(
            """
            SELECT pipeline_run_key
            FROM fact_pipeline_runs
            WHERE run_id = ?
            ORDER BY pipeline_run_key NULLS LAST
            LIMIT 1
            """,
            [state.run_id],
        ).fetchone()
        connection.execute("DELETE FROM fact_pipeline_runs WHERE run_id = ?", [state.run_id])
        connection.execute(
            """
            INSERT INTO fact_pipeline_runs (
                pipeline_run_key,
                run_id,
                started_at,
                finished_at,
                duration_seconds,
                status,
                rows_processed,
                rows_rejected,
                quality_rules,
                quality_approval_rate
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                existing_key[0] if existing_key else None,
                state.run_id,
                state.started_at,
                state.finished_at,
                state.duration_seconds,
                state.status,
                state.rows_processed,
                state.rows_rejected,
                state.quality_rules,
                state.quality_approval_rate,
            ],
        )
        connection.execute("COMMIT")
        connection.execute(
            """
            CREATE OR REPLACE VIEW vw_pipeline_history AS
            SELECT
                run_id,
                started_at,
                finished_at AS ended_at,
                status,
                CAST(NULL AS VARCHAR) AS stage,
                CAST(NULL AS BIGINT) AS rows_read,
                rows_processed,
                rows_rejected,
                CAST(NULL AS BIGINT) AS warning_count,
                duration_seconds,
                CAST(NULL AS BIGINT) AS seed
            FROM fact_pipeline_runs
            """
        )
    except (duckdb.Error, ValueError) as exc:
        with suppress(duckdb.Error):
            connection.execute("ROLLBACK")
        raise DatabaseError("Não foi possível persistir o estado da execução do Pipeline.") from exc
    finally:
        connection.close()


class PipelineRunLifecycle:
    """Transições idempotentes de um único run_id."""

    def __init__(
        self,
        database_path: Path,
        run_id: str,
        started_at: pd.Timestamp,
    ) -> None:
        self.database_path = database_path
        self.run_id = run_id
        self.started_at = started_at

    def start(self) -> None:
        persist_pipeline_run_state(
            self.database_path,
            PipelineRunState(self.run_id, self.started_at, None, "running"),
        )

    def finish(
        self,
        status: str,
        *,
        finished_at: pd.Timestamp | None = None,
        rows_processed: int | None = None,
        rows_rejected: int | None = None,
    ) -> None:
        if status not in {"success", "failed"}:
            raise ValueError("A finalização aceita apenas success ou failed.")
        finished = finished_at or pd.Timestamp.now(tz="UTC")
        duration = max(0.0, float((finished - self.started_at).total_seconds()))
        persist_pipeline_run_state(
            self.database_path,
            PipelineRunState(
                self.run_id,
                self.started_at,
                finished,
                status,
                round(duration, 4),
                rows_processed,
                rows_rejected,
            ),
        )

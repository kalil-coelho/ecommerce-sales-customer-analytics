"""Contrato funcional da área de execução atual do Pipeline."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd


class PipelinePageDataError(ValueError):
    """Indica inconsistência no grão ou nos tempos do Pipeline."""


@dataclass(frozen=True, slots=True)
class CurrentPipelineRun:
    """Resumo e etapas vinculados deterministicamente ao mesmo run."""

    run_id: str | None
    summary: pd.DataFrame
    stages: pd.DataFrame


@dataclass(frozen=True, slots=True)
class PipelineTiming:
    """Tempos reconciliados da execução e das etapas."""

    started_at: pd.Timestamp | None
    finished_at: pd.Timestamp | None
    total_seconds: float | None
    stage_seconds: float | None
    overhead_seconds: float | None


def _timestamp_series(frame: pd.DataFrame, column: str) -> pd.Series:
    if column not in frame:
        return pd.Series(pd.NaT, index=frame.index, dtype="datetime64[ns, UTC]")
    return pd.to_datetime(frame[column], errors="coerce", utc=True)


def _validate_run_grain(runs: pd.DataFrame) -> None:
    if runs.empty:
        return
    if "run_id" not in runs:
        raise PipelinePageDataError("O resumo do Pipeline não possui run_id.")
    duplicated = runs["run_id"].astype("string").duplicated(keep=False)
    if duplicated.any():
        ids = ", ".join(sorted(runs.loc[duplicated, "run_id"].astype(str).unique()))
        raise PipelinePageDataError(f"Mais de um resumo para run_id: {ids}.")


def _ordered_stages(stages: pd.DataFrame, run_id: str) -> pd.DataFrame:
    if stages.empty:
        return stages.copy()
    required = {"run_id", "stage_name"}
    missing = required.difference(stages.columns)
    if missing:
        raise PipelinePageDataError(
            f"Etapas sem colunas obrigatórias: {', '.join(sorted(missing))}."
        )
    selected = stages.loc[stages["run_id"].astype(str).eq(run_id)].copy()
    duplicated = selected["stage_name"].astype("string").duplicated(keep=False)
    if duplicated.any():
        names = ", ".join(sorted(selected.loc[duplicated, "stage_name"].astype(str).unique()))
        raise PipelinePageDataError(f"Etapas duplicadas na execução {run_id}: {names}.")
    selected["_stage_started"] = _timestamp_series(selected, "started_at")
    if "stage_order" in selected and selected["stage_order"].notna().any():
        selected["_stage_order"] = pd.to_numeric(selected["stage_order"], errors="coerce")
        order = ["_stage_order", "_stage_started", "stage_name"]
    else:
        order = ["_stage_started", "stage_name"]
    return (
        selected.sort_values(order, kind="stable", na_position="last")
        .drop(columns=["_stage_started", "_stage_order"], errors="ignore")
        .reset_index(drop=True)
    )


def select_current_pipeline_run(
    runs: pd.DataFrame,
    stages: pd.DataFrame,
) -> CurrentPipelineRun:
    """Seleciona por started_at e run_id, sem misturar execuções."""

    _validate_run_grain(runs)
    if not runs.empty:
        prepared = runs.copy()
        prepared["_run_started"] = _timestamp_series(prepared, "started_at")
        prepared["_run_id"] = prepared["run_id"].astype("string")
        current = prepared.sort_values(
            ["_run_started", "_run_id"],
            kind="stable",
            na_position="first",
        ).tail(1)
        run_id = str(current["run_id"].iloc[0])
        summary = current.drop(columns=["_run_started", "_run_id"]).reset_index(drop=True)
        return CurrentPipelineRun(run_id, summary, _ordered_stages(stages, run_id))

    if stages.empty:
        return CurrentPipelineRun(None, runs.copy(), stages.copy())
    required = {"run_id", "started_at"}
    missing = required.difference(stages.columns)
    if missing:
        raise PipelinePageDataError(
            f"Não é possível determinar o run atual pelas etapas: "
            f"{', '.join(sorted(missing))} ausente(s)."
        )
    candidates = (
        stages.assign(_started=_timestamp_series(stages, "started_at"))
        .groupby("run_id", as_index=False)["_started"]
        .min()
    )
    candidates["_run_id"] = candidates["run_id"].astype("string")
    run_id = str(candidates.sort_values(["_started", "_run_id"], kind="stable").iloc[-1]["run_id"])
    return CurrentPipelineRun(run_id, runs.copy(), _ordered_stages(stages, run_id))


def pipeline_timing(summary: pd.DataFrame, stages: pd.DataFrame) -> PipelineTiming:
    """Calcula duração total por timestamps e overhead sem mascarar inconsistências."""

    started = _timestamp_series(summary, "started_at").dropna()
    finished = _timestamp_series(summary, "ended_at").dropna()
    if finished.empty:
        finished = _timestamp_series(summary, "finished_at").dropna()
    started_at = started.iloc[0] if not started.empty else None
    finished_at = finished.iloc[0] if not finished.empty else None
    total = (
        float((finished_at - started_at).total_seconds())
        if started_at is not None and finished_at is not None
        else None
    )
    stage_duration = (
        pd.to_numeric(stages["duration_seconds"], errors="coerce")
        if "duration_seconds" in stages
        else pd.Series(dtype=float)
    )
    stage_sum = (
        float(stage_duration.sum(min_count=1))
        if not stage_duration.empty and stage_duration.notna().any()
        else None
    )
    overhead = total - stage_sum if total is not None and stage_sum is not None else None
    return PipelineTiming(started_at, finished_at, total, stage_sum, overhead)


def optional_numeric_value(frame: pd.DataFrame, column: str) -> float | None:
    """Lê uma medida do resumo sem converter ausência em zero."""

    if frame.empty or column not in frame:
        return None
    values = pd.to_numeric(frame[column], errors="coerce").dropna()
    return float(values.iloc[0]) if not values.empty else None

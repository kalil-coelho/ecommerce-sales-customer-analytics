"""Contrato temporal compartilhado pelos históricos técnicos."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from ecommerce_analytics.dashboard.formatting import (
    format_datetime_seconds,
    format_duration,
    format_number,
    format_percent,
    localize_value,
)

HISTORY_DISPLAY_LIMIT = 15


class HistoryDataError(ValueError):
    """Indica violação do grão de uma execução na fonte histórica."""


@dataclass(frozen=True, slots=True)
class HistoryScope:
    """Resultado cronológico limitado sem remover dados da fonte."""

    frame: pd.DataFrame
    total_runs: int
    displayed_runs: int


def _prepare_run_history(
    frame: pd.DataFrame,
    *,
    timestamp_column: str,
    limit: int = HISTORY_DISPLAY_LIMIT,
) -> HistoryScope:
    if limit <= 0:
        raise ValueError("O limite do histórico deve ser positivo.")
    if frame.empty:
        return HistoryScope(frame.copy(), 0, 0)
    required = {"run_id", timestamp_column}
    missing = required.difference(frame.columns)
    if missing:
        raise HistoryDataError(
            f"Fonte histórica sem colunas obrigatórias: {', '.join(sorted(missing))}."
        )
    duplicated = frame["run_id"].astype("string").duplicated(keep=False)
    if duplicated.any():
        run_ids = ", ".join(sorted(frame.loc[duplicated, "run_id"].astype(str).unique()))
        raise HistoryDataError(f"Mais de uma observação para run_id: {run_ids}.")

    prepared = frame.copy()
    prepared["_history_timestamp"] = pd.to_datetime(
        prepared[timestamp_column], errors="coerce", utc=True
    )
    prepared = prepared.sort_values(
        ["_history_timestamp", "run_id"],
        kind="stable",
        na_position="first",
    )
    total = len(prepared)
    prepared = prepared.tail(limit).copy()
    prepared["axis_label"] = prepared["_history_timestamp"].map(history_axis_label)
    prepared["timestamp_label"] = prepared["_history_timestamp"].map(format_datetime_seconds)
    if "status" in prepared:
        prepared["status_label"] = prepared["status"].map(localize_value)
    elif "run_status" in prepared:
        prepared["status_label"] = prepared["run_status"].map(localize_value)
    return HistoryScope(prepared.reset_index(drop=True), total, len(prepared))


def history_axis_label(value: object) -> str:
    """Formata instante compacto sem perder dia e hora."""

    timestamp = pd.to_datetime(value, errors="coerce")
    if pd.isna(timestamp):
        return "Sem horário"
    return timestamp.strftime("%d/%m %H:%M")


def prepare_quality_history(
    summary: pd.DataFrame,
    *,
    limit: int = HISTORY_DISPLAY_LIMIT,
) -> HistoryScope:
    """Prepara a view canônica no grão de uma linha por execução."""

    return _prepare_run_history(summary, timestamp_column="executed_at", limit=limit)


def prepare_pipeline_history(
    history: pd.DataFrame,
    *,
    limit: int = HISTORY_DISPLAY_LIMIT,
) -> HistoryScope:
    """Prepara o histórico do Pipeline sem agregar duplicações no gráfico."""

    scope = _prepare_run_history(history, timestamp_column="started_at", limit=limit)
    prepared = scope.frame
    if not prepared.empty and "duration_seconds" in prepared:
        prepared["duration_label"] = prepared["duration_seconds"].map(format_duration)
    return HistoryScope(prepared, scope.total_runs, scope.displayed_runs)


def validate_pipeline_stages(stages: pd.DataFrame, *, run_id: str) -> pd.DataFrame:
    """Garante uma etapa única e pertencente à execução selecionada."""

    if stages.empty:
        return stages.copy()
    required = {"run_id", "stage_name"}
    missing = required.difference(stages.columns)
    if missing:
        raise HistoryDataError(f"Etapas sem colunas obrigatórias: {', '.join(sorted(missing))}.")
    selected = stages.loc[stages["run_id"].astype(str).eq(str(run_id))].copy()
    duplicated = selected["stage_name"].astype("string").duplicated(keep=False)
    if duplicated.any():
        names = ", ".join(sorted(selected.loc[duplicated, "stage_name"].astype(str).unique()))
        raise HistoryDataError(f"Etapas duplicadas na execução {run_id}: {names}.")
    if "stage_order" in selected and selected["stage_order"].notna().any():
        selected["_stage_order"] = pd.to_numeric(selected["stage_order"], errors="coerce")
        order = ["_stage_order", "started_at", "stage_name"]
    else:
        order = ["started_at", "stage_name"]
    return (
        selected.sort_values(order, kind="stable", na_position="last")
        .drop(columns="_stage_order", errors="ignore")
        .reset_index(drop=True)
    )


def quality_tooltip_frame(history: pd.DataFrame) -> pd.DataFrame:
    """Produz textos pt-BR do tooltip sem expor nomes físicos."""

    columns = {
        "run_id": "execution",
        "timestamp_label": "started",
        "status_label": "status",
    }
    tooltip = history.reindex(columns=columns).rename(columns=columns)
    for source, target in (
        ("rules_executed", "rules"),
        ("rules_failed", "failed_rules"),
        ("occurrences", "occurrences"),
        ("unique_affected_records", "affected_records"),
        ("quarantined_records", "quarantines"),
    ):
        tooltip[target] = history.get(source, pd.Series(index=history.index, dtype=float)).map(
            format_number
        )
    tooltip["approval_rate"] = history.get(
        "rule_approval_rate", pd.Series(index=history.index, dtype=float)
    ).map(format_percent)
    return tooltip


def pipeline_tooltip_frame(history: pd.DataFrame) -> pd.DataFrame:
    """Produz textos do tooltip de Pipeline no mesmo grão de execução."""

    columns = {
        "run_id": "execution",
        "timestamp_label": "started",
        "duration_label": "duration",
        "status_label": "status",
        "stages_label": "stages",
        "processed_label": "processed",
        "rejected_label": "rejected",
    }
    return history.reindex(columns=columns).rename(columns=columns)

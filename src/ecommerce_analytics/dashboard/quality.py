"""Contrato canônico da página de qualidade dos dados."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True, slots=True)
class QualityMetrics:
    rules_executed: int
    rules_passed: int
    rules_failed: int
    rule_approval_rate: float | None
    occurrences: int
    unique_affected_records: int
    records_with_multiple_occurrences: int
    quarantined_records: int
    non_quarantined_records: int
    occurrences_per_affected_record: float | None


def _record_key(frame: pd.DataFrame) -> pd.Series:
    if frame.empty:
        return pd.Series(dtype="string")
    return frame["entity"].astype("string") + "|" + frame["record_id"].astype("string")


def quality_metrics(rules: pd.DataFrame, occurrences: pd.DataFrame) -> QualityMetrics:
    """Reconcilia regras agregadas com o fato no grão de ocorrência."""

    status = rules.get("status", pd.Series(dtype="string")).astype("string").str.casefold()
    passed = int(status.eq("passed").sum())
    failed = int(status.eq("failed").sum())
    keys = _record_key(occurrences)
    unique_records = int(keys.nunique())
    counts = keys.value_counts()
    quarantined = (
        int(keys.loc[occurrences["quarantined_flag"].fillna(False)].nunique())
        if "quarantined_flag" in occurrences
        else 0
    )
    occurrence_count = len(occurrences)
    return QualityMetrics(
        rules_executed=len(rules),
        rules_passed=passed,
        rules_failed=failed,
        rule_approval_rate=(passed / len(rules)) if len(rules) else None,
        occurrences=occurrence_count,
        unique_affected_records=unique_records,
        records_with_multiple_occurrences=int((counts > 1).sum()),
        quarantined_records=quarantined,
        non_quarantined_records=max(unique_records - quarantined, 0),
        occurrences_per_affected_record=(
            occurrence_count / unique_records if unique_records else None
        ),
    )


def filter_quality_frames(
    rules: pd.DataFrame,
    occurrences: pd.DataFrame,
    *,
    run_ids: list[str] | None = None,
    severities: list[str] | None = None,
    entities: list[str] | None = None,
    rule_codes: list[str] | None = None,
    statuses: list[str] | None = None,
    quarantined: bool | None = None,
    start_date: pd.Timestamp | None = None,
    end_date: pd.Timestamp | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Aplica o mesmo contrato de filtros às regras e ocorrências."""

    filtered_rules = rules.copy()
    filtered_occurrences = occurrences.copy()
    filters = (
        ("run_id", run_ids),
        ("severity", severities),
    )
    for column, values in filters:
        if values:
            filtered_rules = filtered_rules.loc[filtered_rules[column].isin(values)]
            filtered_occurrences = filtered_occurrences.loc[
                filtered_occurrences[column].isin(values)
            ]
    if entities:
        filtered_rules = filtered_rules.loc[filtered_rules["table_name"].isin(entities)]
        filtered_occurrences = filtered_occurrences.loc[
            filtered_occurrences["entity"].isin(entities)
        ]
    if rule_codes:
        filtered_rules = filtered_rules.loc[filtered_rules["rule_id"].isin(rule_codes)]
        filtered_occurrences = filtered_occurrences.loc[
            filtered_occurrences["rule_code"].isin(rule_codes)
        ]
    if statuses:
        filtered_rules = filtered_rules.loc[filtered_rules["status"].isin(statuses)]
        allowed_rules = set(filtered_rules["rule_id"].astype(str))
        filtered_occurrences = filtered_occurrences.loc[
            filtered_occurrences["rule_code"].astype(str).isin(allowed_rules)
        ]
    if quarantined is not None:
        filtered_occurrences = filtered_occurrences.loc[
            filtered_occurrences["quarantined_flag"].fillna(False).eq(quarantined)
        ]
        allowed_pairs = set(
            zip(
                filtered_occurrences["run_id"].astype(str),
                filtered_occurrences["rule_code"].astype(str),
                strict=False,
            )
        )
        filtered_rules = filtered_rules.loc[
            [
                (str(run_id), str(rule_id)) in allowed_pairs
                for run_id, rule_id in zip(
                    filtered_rules["run_id"],
                    filtered_rules["rule_id"],
                    strict=False,
                )
            ]
        ]
    if start_date is not None or end_date is not None:
        rule_dates = pd.to_datetime(filtered_rules["run_at"], errors="coerce", utc=True)
        occurrence_dates = pd.to_datetime(
            filtered_occurrences["detected_at"], errors="coerce", utc=True
        )
        if start_date is not None:
            normalized_start = pd.to_datetime(start_date, utc=True)
            filtered_rules = filtered_rules.loc[rule_dates >= normalized_start]
            filtered_occurrences = filtered_occurrences.loc[occurrence_dates >= normalized_start]
        if end_date is not None:
            end_exclusive = pd.to_datetime(end_date, utc=True) + pd.offsets.Day(1)
            filtered_rules = filtered_rules.loc[rule_dates < end_exclusive]
            filtered_occurrences = filtered_occurrences.loc[occurrence_dates < end_exclusive]
    return filtered_rules.reset_index(drop=True), filtered_occurrences.reset_index(drop=True)


def quality_history(rules: pd.DataFrame, occurrences: pd.DataFrame) -> pd.DataFrame:
    """Produz uma linha reconciliada por execução para o gráfico histórico."""

    rows: list[dict[str, object]] = []
    for run_id, run_rules in rules.groupby("run_id", sort=False):
        run_occurrences = occurrences.loc[occurrences["run_id"].eq(run_id)]
        metrics = quality_metrics(run_rules, run_occurrences)
        rows.append(
            {
                "run_id": run_id,
                "executed_at": pd.to_datetime(run_rules["run_at"], errors="coerce").min(),
                "rules_executed": metrics.rules_executed,
                "rules_passed": metrics.rules_passed,
                "rules_failed": metrics.rules_failed,
                "rule_approval_rate": metrics.rule_approval_rate,
                "occurrences": metrics.occurrences,
                "unique_affected_records": metrics.unique_affected_records,
                "quarantined_records": metrics.quarantined_records,
            }
        )
    return pd.DataFrame(rows).sort_values("executed_at").reset_index(drop=True)


def quality_reconciliation(
    metrics: QualityMetrics,
    *,
    run_label: str,
) -> pd.DataFrame:
    """Tabela técnica com fórmula e significado dos indicadores."""

    rows = (
        ("Regras executadas", metrics.rules_executed, "COUNT(rule_id)", "regra por execução"),
        (
            "Regras aprovadas",
            metrics.rules_passed,
            "COUNT(rule_id) WHERE status = 'passed'",
            "regra por execução",
        ),
        (
            "Regras reprovadas",
            metrics.rules_failed,
            "COUNT(rule_id) WHERE status = 'failed'",
            "regra por execução",
        ),
        (
            "Taxa de regras aprovadas",
            metrics.rule_approval_rate,
            "regras aprovadas / regras executadas",
            "execução",
        ),
        ("Ocorrências", metrics.occurrences, "COUNT(occurrence_id)", "violação de regra"),
        (
            "Registros únicos afetados",
            metrics.unique_affected_records,
            "COUNT(DISTINCT entity, record_id)",
            "registro de origem",
        ),
        (
            "Registros com múltiplas violações",
            metrics.records_with_multiple_occurrences,
            "COUNT(registro) WHERE ocorrências > 1",
            "registro de origem",
        ),
        (
            "Registros em quarentena",
            metrics.quarantined_records,
            "COUNT(DISTINCT registro) WHERE quarantined_flag",
            "registro bloqueado",
        ),
        (
            "Registros afetados não bloqueados",
            metrics.non_quarantined_records,
            "registros únicos afetados - registros em quarentena",
            "registro sinalizado",
        ),
    )
    return pd.DataFrame(
        [
            {
                "indicator": indicator,
                "value": value,
                "formula": formula,
                "source": "fact_data_quality / fact_data_quality_occurrences",
                "grain": grain,
                "run": run_label,
                "meaning": indicator,
            }
            for indicator, value, formula, grain in rows
        ]
    )


def severity_contract() -> pd.DataFrame:
    """Documenta a ação efetivamente implementada por severidade."""

    return pd.DataFrame(
        [
            {
                "severity": "INFO",
                "pipeline_continues": "Sim",
                "default_action": "Sinalização informativa",
                "record_rejected": "Não por severidade",
                "run_interrupted": "Não",
            },
            {
                "severity": "WARNING",
                "pipeline_continues": "Sim",
                "default_action": "Revisão recomendada",
                "record_rejected": "Não por severidade",
                "run_interrupted": "Não",
            },
            {
                "severity": "ERROR",
                "pipeline_continues": "Sim",
                "default_action": "Sinalização; limpeza decide bloqueio",
                "record_rejected": "Somente se regra de limpeza bloquear",
                "run_interrupted": "Não",
            },
            {
                "severity": "CRITICAL",
                "pipeline_continues": "Sim nesta demonstração",
                "default_action": "Prioridade máxima; limpeza decide bloqueio",
                "record_rejected": "Somente se regra de limpeza bloquear",
                "run_interrupted": "Não nesta demonstração",
            },
        ]
    )


__all__ = [
    "QualityMetrics",
    "filter_quality_frames",
    "quality_history",
    "quality_metrics",
    "quality_reconciliation",
    "severity_contract",
]

"""Cálculos leves e determinísticos usados nas páginas do dashboard."""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
import pandas as pd

from ecommerce_analytics.dashboard.filtering import (
    datetime_series,
    numeric_series,
    resolve_column,
)


def safe_divide(numerator: float, denominator: float) -> float | None:
    """Divide apenas quando o denominador é válido."""

    if not np.isfinite(denominator) or denominator == 0:
        return None
    result = numerator / denominator
    return float(result) if np.isfinite(result) else None


def total_metric(frame: pd.DataFrame, logical_name: str) -> float:
    """Soma uma métrica disponível, ignorando nulos."""

    series = numeric_series(frame, logical_name)
    if series.empty:
        return 0.0
    return float(series.fillna(0).sum())


def average_metric(frame: pd.DataFrame, logical_name: str) -> float | None:
    """Calcula média de uma métrica disponível."""

    series = numeric_series(frame, logical_name).dropna()
    if series.empty:
        return None
    return float(series.mean())


def normalise_rate(value: float | int | None) -> float | None:
    """Normaliza taxas representadas como proporção ou percentual."""

    if value is None or pd.isna(value):
        return None
    numeric = float(value)
    return numeric / 100 if abs(numeric) > 1.5 else numeric


def average_rate(frame: pd.DataFrame, logical_name: str) -> float | None:
    """Média de uma taxa com normalização para a escala 0-1."""

    value = average_metric(frame, logical_name)
    return normalise_rate(value)


def count_orders(frame: pd.DataFrame) -> int:
    """Conta pedidos respeitando o grão agregado ou identificador da relação."""

    aggregate = numeric_series(frame, "orders")
    if not aggregate.empty and aggregate.notna().any():
        return round(float(aggregate.fillna(0).sum()))
    order_column = resolve_column(frame, "order_id")
    if order_column is not None:
        return int(frame[order_column].nunique(dropna=True))
    return len(frame)


def count_customers(frame: pd.DataFrame) -> int:
    """Conta clientes únicos ou usa uma contagem já agregada."""

    customer_column = resolve_column(frame, "customer_id")
    if customer_column is not None:
        return int(frame[customer_column].nunique(dropna=True))
    aggregate = numeric_series(frame, "customers")
    if not aggregate.empty and aggregate.notna().any():
        return round(float(aggregate.fillna(0).sum()))
    return 0


def count_distinct(frame: pd.DataFrame, logical_name: str) -> int:
    """Conta entidades distintas pela coluna canônica disponível."""

    column = resolve_column(frame, logical_name)
    if column is None or frame.empty:
        return 0
    return int(frame[column].nunique(dropna=True))


def ticket_metric(frame: pd.DataFrame) -> float | None:
    """Calcula ticket pela razão receita/pedidos, com fallback explícito."""

    revenue = total_metric(frame, "revenue")
    orders = count_orders(frame)
    ratio = safe_divide(revenue, float(orders))
    if ratio is not None:
        return ratio
    return average_metric(frame, "average_ticket")


def margin_rate_metric(frame: pd.DataFrame) -> float | None:
    """Calcula margem/receita para manter consistência entre os cards."""

    revenue = total_metric(frame, "revenue")
    margin = total_metric(frame, "margin")
    ratio = safe_divide(margin, revenue)
    if ratio is not None:
        return ratio
    return average_rate(frame, "margin_rate")


def latest_value(
    frame: pd.DataFrame,
    logical_name: str,
    *,
    temporal_names: Sequence[str] = ("month", "date"),
) -> float | None:
    """Obtém o valor mais recente de uma série temporal."""

    metric_column = resolve_column(frame, logical_name)
    if metric_column is None or frame.empty:
        return None
    prepared = frame.copy()
    temporal_column = next(
        (
            resolve_column(prepared, name)
            for name in temporal_names
            if resolve_column(prepared, name) is not None
        ),
        None,
    )
    if temporal_column is not None:
        prepared["_dashboard_time"] = pd.to_datetime(prepared[temporal_column], errors="coerce")
        prepared = prepared.sort_values("_dashboard_time")
    values = pd.to_numeric(prepared[metric_column], errors="coerce").dropna()
    if values.empty:
        return None
    return float(values.iloc[-1])


def period_growth(frame: pd.DataFrame, logical_name: str = "revenue") -> float | None:
    """Calcula a variação dos dois últimos períodos completos disponíveis."""

    trend = time_series(frame, logical_name, frequency="MS")
    values = trend["value"].dropna() if not trend.empty else pd.Series(dtype=float)
    if len(values) < 2:
        return None
    previous, current = float(values.iloc[-2]), float(values.iloc[-1])
    return safe_divide(current - previous, previous)


def time_series(
    frame: pd.DataFrame,
    metric_name: str,
    *,
    frequency: str = "MS",
    aggregation: str = "sum",
) -> pd.DataFrame:
    """Agrega uma métrica por período e retorna colunas `period` e `value`."""

    if frame.empty:
        return pd.DataFrame(columns=["period", "value"])
    period = datetime_series(frame, "month")
    if period.empty or not period.notna().any():
        period = datetime_series(frame, "date")
    metric = numeric_series(frame, metric_name)
    if period.empty or metric.empty:
        return pd.DataFrame(columns=["period", "value"])

    prepared = pd.DataFrame({"period": period, "value": metric}).dropna(subset=["period"])
    if prepared.empty:
        return prepared
    prepared["period"] = prepared["period"].dt.to_period(frequency[0]).dt.to_timestamp()
    if aggregation == "mean":
        result = prepared.groupby("period", as_index=False)["value"].mean()
    else:
        result = prepared.groupby("period", as_index=False)["value"].sum()
    return result.sort_values("period")


def grouped_metric(
    frame: pd.DataFrame,
    dimension_name: str,
    metric_name: str,
    *,
    aggregation: str = "sum",
    top_n: int | None = None,
    ascending: bool = False,
) -> pd.DataFrame:
    """Agrupa uma métrica por dimensão com schema de saída estável."""

    dimension = resolve_column(frame, dimension_name)
    metric = resolve_column(frame, metric_name)
    if frame.empty or dimension is None or (metric is None and aggregation != "count"):
        return pd.DataFrame(columns=["dimension", "value"])

    prepared = pd.DataFrame({"dimension": frame[dimension]})
    if metric is None:
        prepared["value"] = 1
    else:
        prepared["value"] = pd.to_numeric(frame[metric], errors="coerce").fillna(0)
    prepared["dimension"] = prepared["dimension"].astype("string").fillna("Não informado")
    prepared = prepared[prepared["dimension"].str.strip() != ""]

    group = prepared.groupby("dimension", as_index=False, dropna=False)["value"]
    if aggregation == "mean":
        result = group.mean()
    elif aggregation == "max":
        result = group.max()
    elif aggregation == "count":
        result = group.count()
    else:
        result = group.sum()
    result = result.sort_values("value", ascending=ascending)
    if top_n is not None:
        result = result.head(top_n)
    return result.reset_index(drop=True)


def boolean_rate(frame: pd.DataFrame, logical_name: str) -> float | None:
    """Calcula a proporção de verdadeiros para flags booleanas ou 0/1."""

    column = resolve_column(frame, logical_name)
    if column is None or frame.empty:
        return None
    series = frame[column]
    if pd.api.types.is_bool_dtype(series):
        return float(series.dropna().mean()) if series.notna().any() else None
    numeric = pd.to_numeric(series, errors="coerce")
    if numeric.notna().any():
        return normalise_rate(float(numeric.dropna().mean()))
    normalised = series.astype("string").str.strip().str.casefold()
    truthy = normalised.isin({"true", "1", "yes", "sim", "late", "atrasado"})
    valid = ~normalised.isin({"", "nan", "<na>"})
    if not valid.any():
        return None
    return float(truthy[valid].mean())


def cohort_matrix(frame: pd.DataFrame) -> pd.DataFrame:
    """Monta matriz de retenção no grão cohort por mês relativo."""

    cohort_column = resolve_column(frame, "cohort_month")
    index_column = resolve_column(frame, "cohort_index")
    rate_column = resolve_column(frame, "retention_rate")
    if frame.empty or cohort_column is None or index_column is None or rate_column is None:
        return pd.DataFrame()

    prepared = frame[[cohort_column, index_column, rate_column]].copy()
    prepared[cohort_column] = (
        pd.to_datetime(prepared[cohort_column], errors="coerce").dt.to_period("M").dt.to_timestamp()
    )
    prepared[index_column] = pd.to_numeric(prepared[index_column], errors="coerce")
    prepared[rate_column] = pd.to_numeric(prepared[rate_column], errors="coerce")
    prepared[rate_column] = prepared[rate_column].map(normalise_rate)
    prepared = prepared.dropna()
    if prepared.empty:
        return pd.DataFrame()
    prepared[index_column] = prepared[index_column].astype(int)
    matrix = prepared.pivot_table(
        index=cohort_column,
        columns=index_column,
        values=rate_column,
        aggfunc="mean",
    ).sort_index()
    matrix.index = matrix.index.strftime("%m/%Y")
    return matrix


def last_run_frame(frame: pd.DataFrame) -> pd.DataFrame:
    """Seleciona todas as etapas da execução mais recente do pipeline."""

    if frame.empty:
        return frame.copy()
    run_column = resolve_column(frame, "run_id")
    start_column = resolve_column(frame, "started_at")
    if run_column is None:
        return frame.copy()
    prepared = frame.copy()
    if start_column is not None:
        prepared["_dashboard_started"] = pd.to_datetime(prepared[start_column], errors="coerce")
        latest_run = (
            prepared.groupby(run_column, dropna=False)["_dashboard_started"]
            .max()
            .sort_values()
            .index[-1]
        )
    else:
        latest_run = prepared[run_column].dropna().iloc[-1]
    return prepared.loc[prepared[run_column] == latest_run].drop(
        columns=["_dashboard_started"], errors="ignore"
    )

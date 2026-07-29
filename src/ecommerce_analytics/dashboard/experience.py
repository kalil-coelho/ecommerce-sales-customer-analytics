"""Cálculos reconciliáveis da página Experiência do cliente."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from ecommerce_analytics.dashboard.filtering import resolve_column


@dataclass(frozen=True, slots=True)
class ReviewMetrics:
    """Numerador, denominador e resultados no grão de review."""

    review_count: int
    score_sum: float
    average_score: float | None
    negative_count: int
    negative_rate: float | None


@dataclass(frozen=True)
class ExperienceAnalysis:
    """Único resultado consumido por cards, gráficos e reconciliação."""

    reviews: pd.DataFrame
    overall: ReviewMetrics
    by_delivery: pd.DataFrame
    by_category: pd.DataFrame
    late: ReviewMetrics
    late_delta: float | None


def valid_review_rows(frame: pd.DataFrame) -> pd.DataFrame:
    """Mantém uma linha por review com nota preenchida."""

    review_id = resolve_column(frame, "review_id")
    score = resolve_column(frame, "review_score")
    if frame.empty or review_id is None or score is None:
        return frame.iloc[0:0].copy()
    valid = frame.loc[pd.to_numeric(frame[score], errors="coerce").notna()].copy()
    return valid.drop_duplicates(subset=[review_id], keep="first")


def review_metrics(frame: pd.DataFrame) -> ReviewMetrics:
    """Calcula SUM(nota) / COUNT(nota) e negativos / COUNT(nota)."""

    valid = valid_review_rows(frame)
    score_column = resolve_column(valid, "review_score")
    if score_column is None or valid.empty:
        return ReviewMetrics(0, 0.0, None, 0, None)
    scores = pd.to_numeric(valid[score_column], errors="coerce")
    count = int(scores.count())
    score_sum = float(scores.sum())
    negative_count = int(scores.le(2).sum())
    return ReviewMetrics(
        review_count=count,
        score_sum=score_sum,
        average_score=score_sum / count if count else None,
        negative_count=negative_count,
        negative_rate=negative_count / count if count else None,
    )


def grouped_review_metrics(frame: pd.DataFrame, dimension: str) -> pd.DataFrame:
    """Resume grupos mutuamente exclusivos a partir das reviews deduplicadas."""

    valid = valid_review_rows(frame)
    dimension_column = resolve_column(valid, dimension)
    score_column = resolve_column(valid, "review_score")
    if valid.empty or dimension_column is None or score_column is None:
        return pd.DataFrame(columns=["dimension", "reviews", "score_sum", "average_score"])
    prepared = valid.assign(
        _dimension=valid[dimension_column].fillna("Não informado"),
        _score=pd.to_numeric(valid[score_column], errors="coerce"),
    )
    return (
        prepared.groupby("_dimension", as_index=False, dropna=False)
        .agg(reviews=("_score", "count"), score_sum=("_score", "sum"))
        .assign(average_score=lambda data: data["score_sum"] / data["reviews"])
        .rename(columns={"_dimension": "dimension"})
    )


def late_score_delta(frame: pd.DataFrame) -> float | None:
    """Retorna média das atrasadas menos a média geral, no mesmo universo."""

    valid = valid_review_rows(frame)
    late_column = resolve_column(valid, "is_late")
    overall = review_metrics(valid).average_score
    if late_column is None or overall is None:
        return None
    late = review_metrics(valid.loc[valid[late_column].fillna(False).astype(bool)])
    return late.average_score - overall if late.average_score is not None else None


def build_experience_analysis(frame: pd.DataFrame) -> ExperienceAnalysis:
    """Constrói todos os números da página a partir do mesmo frame filtrado."""

    valid = valid_review_rows(frame)
    late_column = resolve_column(valid, "is_late")
    prepared = valid.assign(
        delivery_situation=(
            valid[late_column]
            .fillna(False)
            .astype(bool)
            .map({True: "Com atraso", False: "No prazo"})
            if late_column is not None
            else "Não informado"
        )
    )
    late_rows = (
        valid.loc[valid[late_column].fillna(False).astype(bool)]
        if late_column is not None
        else valid.iloc[0:0]
    )
    return ExperienceAnalysis(
        reviews=valid,
        overall=review_metrics(valid),
        by_delivery=grouped_review_metrics(prepared, "delivery_situation"),
        by_category=grouped_review_metrics(valid, "category"),
        late=review_metrics(late_rows),
        late_delta=late_score_delta(valid),
    )

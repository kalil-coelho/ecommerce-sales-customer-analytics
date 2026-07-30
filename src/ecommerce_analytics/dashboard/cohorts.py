"""Contrato metodológico da apresentação de coortes."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from ecommerce_analytics.dashboard.filtering import (
    datetime_series,
    numeric_series,
)
from ecommerce_analytics.dashboard.metrics import safe_divide


@dataclass(frozen=True, slots=True)
class LatestCohortRetention:
    """Retenção ponderada das coortes maduras no último mês completo."""

    activity_month: pd.Timestamp | None
    active_customers: int
    eligible_customers: int
    rate: float | None
    cohort_count: int
    minimum_age: int | None
    maximum_age: int | None


def latest_complete_weighted_retention(frame: pd.DataFrame) -> LatestCohortRetention:
    """Agrega numeradores e denominadores, excluindo M0 e meses incompletos."""

    if frame.empty:
        return LatestCohortRetention(None, 0, 0, None, 0, None, None)
    activity_month = datetime_series(frame, "activity_month")
    cohort_index = numeric_series(frame, "cohort_index")
    active = numeric_series(frame, "active_customers")
    cohort_size = numeric_series(frame, "cohort_size")
    complete = frame.get("is_complete_month", pd.Series(True, index=frame.index))
    eligible = (
        activity_month.notna()
        & cohort_index.gt(0)
        & complete.fillna(False).astype(bool)
        & active.notna()
        & cohort_size.gt(0)
    )
    if not eligible.any():
        return LatestCohortRetention(None, 0, 0, None, 0, None, None)
    latest_month = activity_month.loc[eligible].max()
    latest_rows = eligible & activity_month.eq(latest_month)
    numerator = int(active.loc[latest_rows].sum())
    denominator = int(cohort_size.loc[latest_rows].sum())
    ages = cohort_index.loc[latest_rows].astype(int)
    cohort_month = datetime_series(frame.loc[latest_rows], "cohort_month")
    return LatestCohortRetention(
        activity_month=latest_month,
        active_customers=numerator,
        eligible_customers=denominator,
        rate=safe_divide(float(numerator), float(denominator)),
        cohort_count=int(cohort_month.nunique()),
        minimum_age=int(ages.min()),
        maximum_age=int(ages.max()),
    )

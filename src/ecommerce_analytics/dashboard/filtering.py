"""Resolução de schema e aplicação dos filtros globais."""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import replace
from datetime import date

import pandas as pd

from ecommerce_analytics.dashboard.constants import COLUMN_ALIASES, FILTER_KEYS
from ecommerce_analytics.dashboard.models import (
    GlobalFilters,
    SellerIdentity,
    SellerIdentityEntry,
)

_NON_ALNUM = re.compile(r"[^a-z0-9]+")


def _normalise_name(value: object) -> str:
    return _NON_ALNUM.sub("_", str(value).strip().lower()).strip("_")


def resolve_column(frame: pd.DataFrame, logical_name: str) -> str | None:
    """Resolve uma coluna real a partir de um nome lógico."""

    aliases = COLUMN_ALIASES.get(logical_name, (logical_name,))
    normalised_columns = {_normalise_name(column): str(column) for column in frame.columns}
    for alias in aliases:
        match = normalised_columns.get(_normalise_name(alias))
        if match is not None:
            return match
    return None


def numeric_series(frame: pd.DataFrame, logical_name: str) -> pd.Series:
    """Retorna uma série numérica; vazia quando a métrica não existe."""

    column = resolve_column(frame, logical_name)
    if column is None:
        return pd.Series(dtype="float64")
    return pd.to_numeric(frame[column], errors="coerce")


def datetime_series(frame: pd.DataFrame, logical_name: str) -> pd.Series:
    """Retorna uma série temporal normalizada."""

    column = resolve_column(frame, logical_name)
    if column is None:
        return pd.Series(dtype="datetime64[ns]")
    return pd.to_datetime(frame[column], errors="coerce")


def text_series(frame: pd.DataFrame, logical_name: str) -> pd.Series:
    """Retorna valores textuais limpos sem converter nulos em texto."""

    column = resolve_column(frame, logical_name)
    if column is None:
        return pd.Series(dtype="string")
    return frame[column].astype("string").str.strip()


def _clean_identity_value(value: object) -> str | None:
    if pd.isna(value):
        return None
    cleaned = " ".join(str(value).strip().split())
    return cleaned if cleaned and cleaned.casefold() not in {"nan", "<na>"} else None


def _identity_key(value: object) -> str:
    cleaned = _clean_identity_value(value)
    return cleaned.casefold() if cleaned is not None else ""


def build_seller_identity(frames: Iterable[pd.DataFrame]) -> SellerIdentity:
    """Constrói IDs canônicos e aliases de vendedor entre relações heterogêneas."""

    id_labels: dict[str, str] = {}
    name_labels: dict[str, str] = {}
    associations: dict[str, Counter[str]] = defaultdict(Counter)

    for frame in frames:
        if frame.empty:
            continue
        id_column = resolve_column(frame, "seller_id")
        name_column = resolve_column(frame, "seller_name")
        ids = frame[id_column] if id_column is not None else pd.Series(pd.NA, index=frame.index)
        names = (
            frame[name_column] if name_column is not None else pd.Series(pd.NA, index=frame.index)
        )
        for raw_id, raw_name in zip(ids, names, strict=True):
            seller_id = _clean_identity_value(raw_id)
            seller_name = _clean_identity_value(raw_name)
            id_key = _identity_key(seller_id) if seller_id is not None else ""
            name_key = _identity_key(seller_name) if seller_name is not None else ""
            if seller_id is not None:
                id_labels.setdefault(id_key, seller_id)
            if seller_name is not None:
                name_labels.setdefault(name_key, seller_name)
            if id_key and name_key:
                associations[id_key][name_key] += 1

    entries: list[SellerIdentityEntry] = []
    associated_names: set[str] = set()
    for id_key, seller_id in id_labels.items():
        name_counts = associations.get(id_key, Counter())
        ordered_name_keys = sorted(
            name_counts,
            key=lambda key: (-name_counts[key], name_labels[key].casefold()),
        )
        associated_names.update(ordered_name_keys)
        seller_names = tuple(name_labels[key] for key in ordered_name_keys)
        label = f"{seller_names[0]} · {seller_id}" if seller_names else seller_id
        entries.append(
            SellerIdentityEntry(
                token=f"id:{id_key}",
                label=label,
                seller_id=seller_id,
                seller_names=seller_names,
            )
        )

    for name_key, seller_name in name_labels.items():
        if name_key in associated_names:
            continue
        entries.append(
            SellerIdentityEntry(
                token=f"name:{name_key}",
                label=seller_name,
                seller_id=None,
                seller_names=(seller_name,),
            )
        )

    entries.sort(key=lambda entry: (entry.label.casefold(), entry.token))
    return SellerIdentity(entries=tuple(entries))


def _period_series(frame: pd.DataFrame) -> pd.Series:
    series = datetime_series(frame, "date")
    if not series.empty and series.notna().any():
        return series
    return datetime_series(frame, "month")


def period_bounds(frames: Iterable[pd.DataFrame]) -> tuple[date | None, date | None]:
    """Encontra os limites temporais disponíveis nas relações de negócio."""

    minima: list[pd.Timestamp] = []
    maxima: list[pd.Timestamp] = []
    for frame in frames:
        if frame.empty:
            continue
        series = _period_series(frame).dropna()
        if not series.empty:
            minima.append(series.min())
            maxima.append(series.max())
    if not minima:
        return None, None
    return min(minima).date(), max(maxima).date()


def collect_filter_options(
    frames: Iterable[pd.DataFrame],
    *,
    seller_identity: SellerIdentity | None = None,
) -> dict[str, tuple[str, ...]]:
    """Coleta opções de dimensões sem pressupor que todas existam em uma view."""

    collected: dict[str, set[str]] = {key: set() for key in FILTER_KEYS}
    materialised_frames = list(frames)
    for frame in materialised_frames:
        if frame.empty:
            continue
        for logical_name in FILTER_KEYS:
            if logical_name == "seller" and seller_identity is not None:
                continue
            series = text_series(frame, logical_name)
            if series.empty:
                continue
            values = series.dropna()
            values = values[(values != "") & (values.str.lower() != "nan")]
            collected[logical_name].update(values.tolist())
    options = {
        key: tuple(sorted(values, key=lambda item: item.casefold()))
        for key, values in collected.items()
    }
    if seller_identity is not None:
        options["seller"] = seller_identity.labels
    return options


def _matches_any(
    frame: pd.DataFrame, logical_names: tuple[str, ...], values: tuple[str, ...]
) -> pd.Series:
    mask = pd.Series(False, index=frame.index, dtype=bool)
    selected = {value.casefold() for value in values}
    for logical_name in logical_names:
        column = resolve_column(frame, logical_name)
        if column is None:
            continue
        comparable = frame[column].astype("string").str.strip().str.casefold()
        mask |= comparable.isin(selected).fillna(False)
    return mask


def _seller_mask(
    frame: pd.DataFrame,
    values: tuple[str, ...],
    seller_identity: SellerIdentity | None,
) -> pd.Series:
    if seller_identity is None:
        return _matches_any(frame, ("seller",), values)

    entries = seller_identity.entries_for(values)
    selected_ids = {
        _identity_key(entry.seller_id) for entry in entries if entry.seller_id is not None
    }
    selected_names = {_identity_key(name) for entry in entries for name in entry.seller_names}
    unresolved = {
        _identity_key(value) for value in values if not seller_identity.canonical_tokens((value,))
    }
    selected_ids.update(unresolved)
    selected_names.update(unresolved)

    mask = pd.Series(False, index=frame.index, dtype=bool)
    id_column = resolve_column(frame, "seller_id")
    name_column = resolve_column(frame, "seller_name")
    if id_column is not None:
        comparable_ids = (
            frame[id_column]
            .astype("string")
            .str.strip()
            .str.replace(r"\s+", " ", regex=True)
            .str.casefold()
        )
        mask |= comparable_ids.isin(selected_ids).fillna(False)
    if name_column is not None:
        comparable_names = (
            frame[name_column]
            .astype("string")
            .str.strip()
            .str.replace(r"\s+", " ", regex=True)
            .str.casefold()
        )
        mask |= comparable_names.isin(selected_names).fillna(False)
    return mask


def apply_global_filters(
    frame: pd.DataFrame,
    filters: GlobalFilters,
    *,
    seller_identity: SellerIdentity | None = None,
) -> pd.DataFrame:
    """Aplica somente filtros cujas dimensões estejam presentes na relação."""

    if frame.empty:
        return frame.copy()

    mask = pd.Series(True, index=frame.index, dtype=bool)
    period = _period_series(frame)
    if not period.empty and period.notna().any():
        if filters.start_date is not None:
            mask &= period.dt.date >= filters.start_date
        if filters.end_date is not None:
            mask &= period.dt.date <= filters.end_date

    dimension_filters: tuple[tuple[tuple[str, ...], tuple[str, ...]], ...] = (
        (("state", "region"), filters.geography),
        (("state",), filters.states),
        (("region",), filters.regions),
        (("category",), filters.categories),
        (("subcategory",), filters.subcategories),
        (("status",), filters.statuses),
        (("rfm_segment",), filters.rfm_segments),
        (("payment_type",), filters.payment_types),
        (("sales_channel",), filters.sales_channels),
    )
    for logical_names, selected in dimension_filters:
        if not selected:
            continue
        available = any(resolve_column(frame, name) is not None for name in logical_names)
        if available:
            mask &= _matches_any(frame, logical_names, selected)

    if filters.sellers:
        seller_available = any(
            resolve_column(frame, name) is not None for name in ("seller_id", "seller_name")
        )
        if seller_available:
            mask &= _seller_mask(frame, filters.sellers, seller_identity)

    return frame.loc[mask].copy()


def filter_frames(
    frames: Mapping[str, pd.DataFrame],
    filters: GlobalFilters,
    *,
    seller_identity: SellerIdentity | None = None,
) -> dict[str, pd.DataFrame]:
    """Aplica o mesmo contrato de filtros a um conjunto nomeado de relações."""

    result: dict[str, pd.DataFrame] = {}
    for relation, frame in frames.items():
        relation_filters = filters
        if relation in {
            "vw_data_quality_summary",
            "fact_data_quality",
            "quarantine",
            "vw_pipeline_history",
            "gold_pipeline_stages",
        }:
            # `status` nessas views descreve a execução técnica, não o pedido.
            relation_filters = replace(filters, statuses=())
        result[relation] = apply_global_filters(
            frame,
            relation_filters,
            seller_identity=seller_identity,
        )
    return result

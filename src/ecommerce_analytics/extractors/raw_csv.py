"""Local-only CSV extractors for the raw layer."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

import pandas as pd

from ecommerce_analytics.generators import TABLE_NAMES


def load_raw_csvs(
    raw_dir: str | Path,
    table_names: Iterable[str] = TABLE_NAMES,
    *,
    required: bool = True,
    encoding: str = "utf-8",
) -> dict[str, pd.DataFrame]:
    """Load named raw CSVs, optionally accepting an incomplete directory."""
    directory = Path(raw_dir)
    names = tuple(table_names)
    if not directory.exists():
        if required:
            raise FileNotFoundError(
                f"Raw data directory not found: {directory}. Generate the demo data first."
            )
        return {}

    tables: dict[str, pd.DataFrame] = {}
    missing: list[str] = []
    for table_name in names:
        path = directory / f"{table_name}.csv"
        if path.is_file():
            tables[table_name] = pd.read_csv(path, encoding=encoding, low_memory=False)
        else:
            missing.append(path.name)

    if missing and required:
        raise FileNotFoundError(
            "Required raw CSV files are missing: "
            f"{', '.join(missing)}. Generate or provide the files first."
        )
    return tables

"""Unit tests for the optional, local-only Olist adapter."""

from __future__ import annotations

import pandas as pd
import pytest

from ecommerce_analytics.extractors import (
    OLIST_EXPECTED_COLUMNS,
    OLIST_FILES,
    OlistExtractor,
    inspect_olist_source,
    load_olist_data,
    validate_olist_columns,
)


def test_absent_olist_source_is_optional(tmp_path) -> None:
    missing_directory = tmp_path / "not-provided"

    assert load_olist_data(missing_directory) == {}
    status = inspect_olist_source(missing_directory)
    assert not status.has_any_file
    assert not status.is_complete
    assert len(status.missing_files) == len(OLIST_FILES)


def test_strict_olist_source_reports_missing_files(tmp_path) -> None:
    with pytest.raises(FileNotFoundError, match="No Olist files"):
        load_olist_data(tmp_path, strict=True)


def test_partial_source_loads_without_download_or_failure(tmp_path) -> None:
    columns = OLIST_EXPECTED_COLUMNS["customers"]
    customer = pd.DataFrame(
        [["C1", "U1", 12345, "cidade_teste", "SP"]],
        columns=columns,
    )
    customer.to_csv(tmp_path / OLIST_FILES["customers"], index=False)

    tables = OlistExtractor(tmp_path).extract()

    assert tuple(tables) == ("customers",)
    assert tables["customers"].iloc[0]["customer_id"] == "C1"
    with pytest.raises(FileNotFoundError, match="incomplete"):
        load_olist_data(tmp_path, strict=True)


def test_schema_validation_is_explicit(tmp_path) -> None:
    pd.DataFrame({"customer_id": ["C1"]}).to_csv(
        tmp_path / OLIST_FILES["customers"],
        index=False,
    )

    tables = load_olist_data(tmp_path)
    missing = validate_olist_columns(tables)
    assert "customer_unique_id" in missing["customers"]

    with pytest.raises(ValueError, match="missing expected columns"):
        load_olist_data(tmp_path, validate_schema=True)

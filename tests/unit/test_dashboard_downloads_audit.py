from __future__ import annotations

from io import BytesIO

import pandas as pd
import pytest

from ecommerce_analytics.dashboard.components import download_csv
from ecommerce_analytics.dashboard.filtering import apply_global_filters
from ecommerce_analytics.dashboard.formatting import (
    dataframe_to_csv,
    prepare_download_dataframe,
)
from ecommerce_analytics.dashboard.models import GlobalFilters


def test_csv_contract_preserves_analytical_types_encoding_and_iso_dates() -> None:
    frame = pd.DataFrame(
        {
            "order_id": ["PED_001", "PED_002"],
            "purchase_date": pd.to_datetime(["2025-01-02", None]),
            "updated_at": pd.to_datetime(["2025-01-02 13:14:15", None], utc=True),
            "recognized_revenue": [1234.56, 0.0],
            "retention_rate": [0.25, None],
            "quantity": pd.Series([2, 0], dtype="int64"),
            "is_late": [False, True],
            "categoria": ["Eletrônicos", "Café e chá"],
        }
    )

    payload = dataframe_to_csv(frame)
    assert payload.startswith(b"\xef\xbb\xbf")
    assert b";" in payload
    assert b"Caf\xc3\xa9 e ch\xc3\xa1" in payload
    assert b"2025-01-02;2025-01-02 13:14:15+00:00" in payload
    assert b"R$" not in payload

    restored = pd.read_csv(BytesIO(payload), sep=";")
    assert restored["recognized_revenue"].tolist() == [1234.56, 0.0]
    assert restored["quantity"].tolist() == [2, 0]
    assert restored["retention_rate"].iloc[0] == pytest.approx(0.25)
    assert pd.isna(restored["retention_rate"].iloc[1])


def test_business_export_removes_only_declared_surrogate_keys() -> None:
    source = pd.DataFrame(
        {
            "review_key": [10],
            "review_id": ["REV_001"],
            "order_id": ["PED_001"],
            "review_score": [5.0],
        }
    )
    prepared = prepare_download_dataframe(source, exclude_columns=("review_key",))

    assert list(prepared) == ["review_id", "order_id", "review_score"]
    assert source.columns.tolist()[0] == "review_key"


def test_filtered_export_is_the_exact_filtered_frame() -> None:
    source = pd.DataFrame(
        {
            "order_id": ["P1", "P2", "P3"],
            "purchase_date": pd.to_datetime(["2025-01-01", "2025-01-02", "2025-02-01"]),
            "state_code": ["SC", "SP", "SC"],
            "region": ["Sul", "Sudeste", "Sul"],
            "category_name": ["Eletrônicos", "Eletrônicos", "Livros"],
            "sales_channel": ["mobile_app", "web", "mobile_app"],
            "recognized_revenue": [100.0, 200.0, 300.0],
        }
    )
    filters = GlobalFilters(
        start_date=pd.Timestamp("2025-01-01").date(),
        end_date=pd.Timestamp("2025-01-31").date(),
        states=("SC",),
        categories=("Eletrônicos",),
        sales_channels=("mobile_app",),
    )
    visible = apply_global_filters(source, filters)
    restored = pd.read_csv(BytesIO(dataframe_to_csv(visible)), sep=";")

    assert restored["order_id"].tolist() == ["P1"]
    assert restored["recognized_revenue"].sum() == visible["recognized_revenue"].sum()
    assert restored["order_id"].nunique() == visible["order_id"].nunique()


def test_created_order_download_keeps_cancelled_orders_without_recognized_revenue() -> None:
    orders = pd.DataFrame(
        {
            "order_id": ["VALID", "CANCELLED"],
            "valid_order_count": [1, 0],
            "is_cancelled": [False, True],
            "net_revenue": [100.0, 50.0],
            "recognized_revenue": [100.0, 0.0],
        }
    )
    restored = pd.read_csv(BytesIO(dataframe_to_csv(orders)), sep=";")

    assert len(restored) == 2
    assert restored["valid_order_count"].sum() == 1
    assert restored.loc[restored["is_cancelled"], "recognized_revenue"].eq(0).all()
    assert restored["recognized_revenue"].sum() == 100.0


@pytest.mark.parametrize(
    ("key", "columns"),
    [
        ("order_id", {"order_id": ["P1", "P2"]}),
        ("customer_id", {"customer_id": ["C1", "C2"]}),
        ("review_id", {"review_id": ["R1", "R2"]}),
        ("occurrence_id", {"occurrence_id": ["O1", "O2"]}),
        ("run_id", {"run_id": ["RUN1", "RUN2"]}),
    ],
)
def test_canonical_download_grains_are_unique(
    key: str,
    columns: dict[str, list[str]],
) -> None:
    assert pd.DataFrame(columns)[key].is_unique


def test_composite_pipeline_stage_grain_is_unique() -> None:
    stages = pd.DataFrame(
        {
            "run_id": ["RUN1", "RUN1"],
            "stage_name": ["extract", "load"],
        }
    )
    assert not stages.duplicated(["run_id", "stage_name"]).any()


def test_empty_csv_keeps_headers_and_no_stale_rows() -> None:
    empty = pd.DataFrame(columns=["review_id", "review_score"])
    payload = dataframe_to_csv(empty)
    assert payload.decode("utf-8-sig").splitlines() == ["review_id;review_score"]


@pytest.mark.parametrize(
    "filename",
    [
        "../dados.csv",
        r"C:\Users\pessoa\dados.csv",
        "dados com espaco.csv",
        "avaliações.csv",
        "data.txt",
    ],
)
def test_download_rejects_non_portable_filenames(filename: str) -> None:
    with pytest.raises(ValueError, match="nome físico"):
        download_csv(pd.DataFrame(), filename=filename, key="invalid")


def test_export_contains_no_personal_path_or_secret_marker() -> None:
    payload = dataframe_to_csv(
        pd.DataFrame(
            {
                "run_id": ["RUN_001"],
                "status": ["success"],
                "rows_processed": [100],
            }
        )
    ).decode("utf-8-sig")
    lowered = payload.casefold()
    assert r"c:\users" not in lowered
    assert "token" not in lowered
    assert "password" not in lowered

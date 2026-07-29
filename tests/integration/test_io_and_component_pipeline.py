"""Local-only integration tests for DuckDB and durable exports."""

from __future__ import annotations

import pandas as pd
import pytest
from openpyxl import load_workbook

from ecommerce_analytics.config import Settings
from ecommerce_analytics.exceptions import DatabaseError
from ecommerce_analytics.exports.exporter import (
    export_all,
    export_csvs,
    export_layer,
    export_quality_workbook,
)
from ecommerce_analytics.loaders.duckdb_loader import (
    execute_sql_file,
    list_tables_and_views,
    load_tables,
    query,
    validate_expected_objects,
)
from ecommerce_analytics.modeling.star import build_star_model
from ecommerce_analytics.pipeline import _build_gold
from ecommerce_analytics.quality.rules import run_quality_checks
from ecommerce_analytics.transformers.cleaning import clean_all


def _quality_fixture() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "rule_id": "DQ_1",
                "rule_name": "Chave obrigatória",
                "description": "A chave deve existir.",
                "table_name": "orders",
                "column_name": "order_id",
                "severity": "critical",
                "occurrence_count": 0,
                "affected_pct": 0.0,
                "status": "passed",
                "run_at": pd.Timestamp("2025-04-01"),
                "examples": "[]",
            },
            {
                "rule_id": "DQ_2",
                "rule_name": "Valor negativo",
                "description": "Valores negativos requerem revisão.",
                "table_name": "payments",
                "column_name": "payment_value",
                "severity": "error",
                "occurrence_count": 1,
                "affected_pct": 0.25,
                "status": "failed",
                "run_at": pd.Timestamp("2025-04-01"),
                "examples": '[{"payment_id":"P1"}]',
            },
        ]
    )


def _quarantine_fixture() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "source_table": "payments",
                "reason": "invalid_payment",
                "record_key": "P1",
                "raw_example": '{"payment_value":"-1"}',
            }
        ]
    )


def test_duckdb_load_query_and_replace_round_trip(tmp_path) -> None:
    database = tmp_path / "db" / "analytics.duckdb"
    first = pd.DataFrame(
        {
            "id": [1, 2],
            "amount": [10.5, 20.0],
            "event_at": pd.to_datetime(["2025-01-01", "2025-01-02"]),
        }
    )

    load_tables(database, {"fact_events": first})
    loaded = query(
        database,
        "SELECT * FROM fact_events WHERE amount > ? ORDER BY id",
        [11],
    )

    assert loaded["id"].tolist() == [2]
    assert loaded["amount"].tolist() == [20.0]
    assert loaded["event_at"].tolist() == [pd.Timestamp("2025-01-02")]

    load_tables(database, {"fact_events": first.iloc[[0]]})
    assert query(database, "SELECT COUNT(*) AS n FROM fact_events").iloc[0]["n"] == 1


def test_duckdb_loader_rejects_unsafe_table_name(tmp_path) -> None:
    database = tmp_path / "analytics.duckdb"

    with pytest.raises(DatabaseError, match="Nome de tabela inválido"):
        load_tables(database, {"orders;drop_table": pd.DataFrame({"id": [1]})})


def test_execute_sql_file_creates_a_view_and_object_inventory(tmp_path) -> None:
    database = tmp_path / "analytics.duckdb"
    load_tables(database, {"fact_sales": pd.DataFrame({"amount": [10, 20]})})
    sql_path = tmp_path / "view.sql"
    sql_path.write_text(
        "CREATE OR REPLACE VIEW vw_sales AS SELECT SUM(amount) AS total FROM fact_sales;",
        encoding="utf-8",
    )

    execute_sql_file(database, sql_path)
    objects = list_tables_and_views(database)
    validation = validate_expected_objects(
        database,
        expected_tables={"fact_sales"},
        expected_views={"vw_sales"},
    )

    assert set(objects["table_name"]) == {"fact_sales", "vw_sales"}
    assert validation["missing_tables"] == set()
    assert validation["missing_views"] == set()
    assert query(database, "SELECT total FROM vw_sales").iloc[0]["total"] == 30


def test_validate_expected_objects_reports_missing_names(tmp_path) -> None:
    database = tmp_path / "analytics.duckdb"
    load_tables(database, {"present": pd.DataFrame({"id": [1]})})

    validation = validate_expected_objects(
        database,
        expected_tables={"present", "missing_table"},
        expected_views={"missing_view"},
    )

    assert validation["missing_tables"] == {"missing_table"}
    assert validation["missing_views"] == {"missing_view"}
    assert validation["tables"] == {"present"}


def test_execute_sql_file_requires_an_existing_script(tmp_path) -> None:
    with pytest.raises(DatabaseError, match="Script SQL obrigatório ausente"):
        execute_sql_file(tmp_path / "db.duckdb", tmp_path / "missing.sql")


def test_invalid_duckdb_query_has_domain_context(tmp_path) -> None:
    database = tmp_path / "analytics.duckdb"
    load_tables(database, {"present": pd.DataFrame({"id": [1]})})

    with pytest.raises(DatabaseError, match="consulta DuckDB falhou"):
        query(database, "SELECT * FROM table_that_does_not_exist")


def test_export_csvs_writes_utf8_bom_and_round_trips(tmp_path) -> None:
    source = pd.DataFrame(
        {
            "name": ["Café", "Chá"],
            "amount": [10.5, 20.0],
            "date": pd.to_datetime(["2025-01-01", "2025-01-02"]),
        }
    )

    paths = export_csvs({"sales": source}, tmp_path, prefix="gold_")
    path = paths["sales"]
    loaded = pd.read_csv(path)

    assert path.name == "gold_sales.csv"
    assert path.read_bytes().startswith(b"\xef\xbb\xbf")
    assert loaded["name"].tolist() == ["Café", "Chá"]
    assert loaded["amount"].tolist() == [10.5, 20.0]


def test_export_layer_writes_readable_parquet(tmp_path) -> None:
    source = pd.DataFrame({"id": [1, 2], "value": ["a", "b"]})

    paths = export_layer({"dim_fixture": source}, tmp_path)
    loaded = pd.read_parquet(paths["dim_fixture"])

    pd.testing.assert_frame_equal(loaded, source)


def test_quality_workbook_has_readable_sheets_and_formatting(tmp_path) -> None:
    path = export_quality_workbook(
        _quality_fixture(),
        _quarantine_fixture(),
        tmp_path / "reports" / "quality.xlsx",
    )
    workbook = load_workbook(path)

    assert workbook.sheetnames == ["Resumo", "Regras", "Quarentena"]
    for worksheet in workbook.worksheets:
        assert worksheet.freeze_panes == "A2"
        assert not worksheet.sheet_view.showGridLines
        assert worksheet["A1"].font.bold
    rules = workbook["Regras"]
    headers = {cell.value: cell.column for cell in rules[1]}
    affected_column = headers["affected_pct"]
    assert rules.cell(row=2, column=affected_column).number_format == "0.00%"
    assert len(rules.conditional_formatting) == 1
    assert len(rules.tables) == 1


def test_export_all_limits_business_csvs_to_published_layers(tmp_path) -> None:
    tables = {
        "dim_customer": pd.DataFrame({"customer_key": [0], "customer_id": ["UNKNOWN"]}),
        "fact_orders": pd.DataFrame({"order_key": [1], "net_revenue": [10.0]}),
        "gold_monthly_kpis": pd.DataFrame({"year_month": ["2025-01"], "net_revenue": [10.0]}),
        "staging_private": pd.DataFrame({"secret": ["not exported"]}),
    }

    paths = export_all(
        tables,
        _quality_fixture(),
        _quarantine_fixture(),
        report_dir=tmp_path / "reports",
        powerbi_dir=tmp_path / "powerbi",
    )

    assert "staging_private" not in paths
    assert {
        "dim_customer",
        "fact_orders",
        "gold_monthly_kpis",
        "quality_csv",
        "quarantine_csv",
        "quality_xlsx",
    } == set(paths)
    assert all(path.is_file() for path in paths.values())
    assert not (tmp_path / "powerbi" / "staging_private.csv").exists()


def test_export_all_uses_latest_quality_run_for_snapshot_files(tmp_path) -> None:
    quality = pd.concat(
        [
            _quality_fixture().assign(run_id="RUN_OLD", run_at=pd.Timestamp("2025-03-01")),
            _quality_fixture().assign(run_id="RUN_NEW", run_at=pd.Timestamp("2025-04-01")),
        ],
        ignore_index=True,
    )

    paths = export_all(
        {"gold_fixture": pd.DataFrame({"value": [1]})},
        quality,
        _quarantine_fixture(),
        report_dir=tmp_path / "reports",
        powerbi_dir=tmp_path / "powerbi",
    )

    csv_snapshot = pd.read_csv(paths["quality_csv"], encoding="utf-8-sig")
    assert set(csv_snapshot["run_id"]) == {"RUN_NEW"}
    workbook = load_workbook(paths["quality_xlsx"], read_only=True)
    rules = workbook["Regras"]
    headers = [cell.value for cell in next(rules.iter_rows(min_row=1, max_row=1))]
    run_id_column = headers.index("run_id") + 1
    run_ids = {
        row[0]
        for row in rules.iter_rows(
            min_row=2,
            min_col=run_id_column,
            max_col=run_id_column,
            values_only=True,
        )
    }
    workbook.close()
    assert run_ids == {"RUN_NEW"}


def test_component_pipeline_raw_to_duckdb_and_parquet(
    raw_tables: dict[str, pd.DataFrame], tmp_path
) -> None:
    """Integration without legacy SQL views: current Python contracts end to end."""
    cleaned = clean_all(raw_tables)
    quality = run_quality_checks(
        raw_tables,
        cleaned.tables,
        cleaned.quarantine,
    )
    model = build_star_model(cleaned.tables)
    settings = Settings(project_root=tmp_path)
    gold = _build_gold(model, settings)
    core_facts = {
        name: frame
        for name, frame in model.facts.items()
        if name
        in {
            "fact_orders",
            "fact_order_items",
            "fact_payments",
            "fact_reviews",
        }
    }
    business_tables = {**model.dimensions, **core_facts, **gold}

    load_tables(settings.database_path, business_tables)
    parquet_paths = export_layer(gold, settings.gold_dir)
    totals = query(
        settings.database_path,
        """
        SELECT
            COUNT(*) AS orders,
            SUM(net_revenue) AS net_revenue,
            SUM(margin_value) AS margin_value
        FROM fact_orders
        WHERE NOT is_canceled
        """,
    ).iloc[0]

    assert totals["orders"] == 3
    assert totals["net_revenue"] == pytest.approx(320)
    assert totals["margin_value"] == pytest.approx(170)
    assert len(parquet_paths) == 9
    assert all(path.is_file() for path in parquet_paths.values())
    assert not quality.empty

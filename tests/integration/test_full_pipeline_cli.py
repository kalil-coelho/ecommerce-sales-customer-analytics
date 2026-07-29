"""Smoke test real da CLI, do pipeline completo e das views versionadas."""

from __future__ import annotations

import shutil
from itertools import pairwise
from pathlib import Path

import duckdb
import pytest

from ecommerce_analytics.cli import main

PROJECT_ROOT = Path(__file__).resolve().parents[2]
EXPECTED_VIEWS = {
    "vw_cancellation_analysis",
    "vw_category_performance",
    "vw_cohort_retention",
    "vw_customer_retention",
    "vw_customer_summary",
    "vw_data_quality_summary",
    "vw_data_quality_occurrences",
    "vw_data_quality_run_summary",
    "vw_delivery_performance",
    "vw_monthly_revenue",
    "vw_operational_funnel",
    "vw_operational_funnel_orders",
    "vw_pipeline_history",
    "vw_product_performance",
    "vw_review_analysis",
    "vw_customer_experience_reviews",
    "vw_rfm_segments",
    "vw_sales_overview",
    "vw_seller_performance",
    "vw_return_analysis",
    "vw_channel_performance",
}


def _prepare_sql(project_root: Path) -> None:
    sql_dir = project_root / "sql"
    sql_dir.mkdir(parents=True)
    for name in ("schema.sql", "views.sql"):
        shutil.copy2(PROJECT_ROOT / "sql" / name, sql_dir / name)


def test_cli_run_all_builds_queryable_project_and_public_commands(
    tmp_path: Path,
    capsys,
) -> None:
    _prepare_sql(tmp_path)
    root_args = ["--project-root", str(tmp_path), "--small"]

    assert main([*root_args, "run-all"]) == 0
    run_output = capsys.readouterr().out
    assert "raw_rows=" in run_output
    assert "quarantine_rows=" in run_output

    database = tmp_path / "database" / "ecommerce_analytics.duckdb"
    assert database.is_file()
    with duckdb.connect(str(database), read_only=True) as connection:
        views = {
            row[0]
            for row in connection.execute(
                """
                SELECT table_name
                FROM information_schema.tables
                WHERE table_schema = 'main' AND table_type = 'VIEW'
                """
            ).fetchall()
        }
        assert views == EXPECTED_VIEWS
        for view in sorted(EXPECTED_VIEWS):
            connection.execute(f'SELECT * FROM "{view}" LIMIT 1').fetchall()
        funnel_columns = {
            row[0] for row in connection.execute("DESCRIBE vw_operational_funnel_orders").fetchall()
        }
        assert {
            "purchase_date",
            "state_code",
            "region",
            "category_name",
            "seller_id",
            "order_status",
            "rfm_segment",
            "payment_type",
            "sales_channel",
        } <= funnel_columns
        reconciled = connection.execute(
            """
            SELECT
                (SELECT ROUND(SUM(net_revenue), 2) FROM fact_orders),
                (SELECT ROUND(SUM(item_net_value), 2) FROM fact_order_items),
                (SELECT ROUND(SUM(net_revenue), 2) FROM gold_monthly_kpis),
                (SELECT ROUND(SUM(net_revenue), 2) FROM vw_sales_overview)
            """
        ).fetchone()
        assert len(set(reconciled)) == 1
        cancellation_reconciled = connection.execute(
            """
            SELECT
                (SELECT COUNT(*) FROM fact_orders),
                (SELECT COUNT(*) FROM vw_cancellation_analysis),
                (SELECT COUNT(DISTINCT order_id) FROM vw_cancellation_analysis),
                (SELECT COUNT(*) FILTER (WHERE is_canceled) FROM fact_orders),
                (
                    SELECT COUNT(DISTINCT order_id)
                        FILTER (WHERE is_cancelled)
                    FROM vw_cancellation_analysis
                ),
                (SELECT SUM(cancelled_orders) FROM vw_cancellation_analysis)
            """
        ).fetchone()
        assert len(set(cancellation_reconciled[:3])) == 1
        assert len(set(cancellation_reconciled[3:])) == 1
        active_customers = connection.execute(
            """
            SELECT
                (
                    SELECT COUNT(DISTINCT customer_id)
                    FROM fact_orders
                    WHERE NOT is_canceled
                ),
                (
                    SELECT COUNT(DISTINCT customer_id)
                    FROM vw_sales_overview
                    WHERE valid_order_count > 0
                )
            """
        ).fetchone()
        assert active_customers[0] == active_customers[1]
        funnel_counts = connection.execute(
            """
            SELECT
                COUNT(DISTINCT order_id),
                COUNT(DISTINCT order_id) FILTER (WHERE stage_paid),
                COUNT(DISTINCT order_id) FILTER (WHERE stage_shipped),
                COUNT(DISTINCT order_id) FILTER (WHERE stage_delivered),
                COUNT(DISTINCT order_id) FILTER (WHERE stage_reviewed)
            FROM vw_operational_funnel_orders
            """
        ).fetchone()
        fact_counts = connection.execute(
            """
            SELECT
                COUNT(*),
                COUNT(*) FILTER (
                    WHERE approved_at IS NOT NULL
                       OR order_key IN (SELECT order_key FROM fact_payments)
                ),
                COUNT(*) FILTER (
                    WHERE (approved_at IS NOT NULL
                           OR order_key IN (SELECT order_key FROM fact_payments))
                      AND shipped_at IS NOT NULL
                ),
                COUNT(*) FILTER (
                    WHERE (approved_at IS NOT NULL
                           OR order_key IN (SELECT order_key FROM fact_payments))
                      AND shipped_at IS NOT NULL
                      AND delivered_at IS NOT NULL
                ),
                COUNT(*) FILTER (
                    WHERE (approved_at IS NOT NULL
                           OR order_key IN (SELECT order_key FROM fact_payments))
                      AND shipped_at IS NOT NULL
                      AND delivered_at IS NOT NULL
                      AND order_key IN (
                          SELECT order_key
                          FROM fact_reviews
                          WHERE review_score IS NOT NULL
                      )
                )
            FROM fact_orders
            """
        ).fetchone()
        assert funnel_counts == fact_counts
        assert all(current <= previous for previous, current in pairwise(funnel_counts))
        experience_reconciliation = connection.execute(
            """
            SELECT
                COUNT(*) AS view_rows,
                COUNT(DISTINCT review_id) AS unique_reviews,
                SUM(review_score) AS view_score_sum,
                AVG(review_score) AS view_average,
                (SELECT COUNT(*) FROM fact_reviews WHERE review_score IS NOT NULL),
                (SELECT SUM(review_score) FROM fact_reviews WHERE review_score IS NOT NULL),
                (SELECT AVG(review_score) FROM fact_reviews WHERE review_score IS NOT NULL)
            FROM vw_customer_experience_reviews
            """
        ).fetchone()
        assert experience_reconciliation[0] == experience_reconciliation[1]
        assert experience_reconciliation[0] == experience_reconciliation[4]
        assert experience_reconciliation[2] == experience_reconciliation[5]
        assert experience_reconciliation[3] == pytest.approx(experience_reconciliation[6])
        finance_reconciliation = connection.execute(
            """
            SELECT
                SUM(recognized_revenue),
                SUM(recognized_cost_value),
                SUM(recognized_margin_value),
                SUM(recognized_margin_value)
                    / NULLIF(SUM(recognized_revenue), 0),
                (
                    SELECT SUM(recognized_revenue)
                    FROM vw_sales_overview
                ),
                (
                    SELECT SUM(recognized_margin_amount)
                    FROM vw_sales_overview
                )
            FROM fact_orders
            WHERE NOT is_canceled
            """
        ).fetchone()
        assert finance_reconciliation[0] - finance_reconciliation[1] == pytest.approx(
            finance_reconciliation[2]
        )
        assert finance_reconciliation[0] == pytest.approx(finance_reconciliation[4])
        assert finance_reconciliation[2] == pytest.approx(finance_reconciliation[5])
        quality_reconciliation = connection.execute(
            """
            WITH latest AS (
                SELECT run_id
                FROM fact_pipeline_runs
                ORDER BY started_at DESC
                LIMIT 1
            )
            SELECT
                (SELECT SUM(occurrence_count)
                 FROM fact_data_quality
                 WHERE run_id = (SELECT run_id FROM latest)),
                (SELECT COUNT(*)
                 FROM fact_data_quality_occurrences
                 WHERE run_id = (SELECT run_id FROM latest)),
                (SELECT COUNT(DISTINCT entity || '|' || record_id)
                 FROM fact_data_quality_occurrences
                 WHERE run_id = (SELECT run_id FROM latest)),
                (SELECT COUNT(DISTINCT entity || '|' || record_id)
                 FROM fact_data_quality_occurrences
                 WHERE run_id = (SELECT run_id FROM latest)
                   AND quarantined_flag),
                (SELECT COUNT(*) FROM quarantine),
                (SELECT COUNT(*) FROM vw_data_quality_run_summary
                 WHERE run_id = (SELECT run_id FROM latest))
            """
        ).fetchone()
        assert quality_reconciliation[0] == quality_reconciliation[1]
        assert quality_reconciliation[2] <= quality_reconciliation[1]
        assert quality_reconciliation[3] == quality_reconciliation[4]
        assert quality_reconciliation[3] > 0
        assert quality_reconciliation[5] == 1
        before_rerun = connection.execute(
            """
            SELECT
                (SELECT COUNT(*) FROM fact_orders),
                (SELECT COUNT(*) FROM fact_order_items),
                (SELECT COUNT(*) FROM fact_returns),
                (SELECT ROUND(SUM(recognized_revenue), 2) FROM fact_orders),
                (SELECT COUNT(*) FROM fact_pipeline_runs)
            """
        ).fetchone()

    assert main([*root_args, "run-pipeline"]) == 0
    capsys.readouterr()
    with duckdb.connect(str(database), read_only=True) as connection:
        after_rerun = connection.execute(
            """
            SELECT
                (SELECT COUNT(*) FROM fact_orders),
                (SELECT COUNT(*) FROM fact_order_items),
                (SELECT COUNT(*) FROM fact_returns),
                (SELECT ROUND(SUM(recognized_revenue), 2) FROM fact_orders),
                (SELECT COUNT(*) FROM fact_pipeline_runs)
            """
        ).fetchone()
    assert after_rerun[:4] == before_rerun[:4]
    assert after_rerun[4] == before_rerun[4] + 1

    assert main([*root_args, "validate"]) == 0
    assert "quarantine_rows=" in capsys.readouterr().out
    assert main([*root_args, "export"]) == 0
    assert "exported_tables=" in capsys.readouterr().out
    assert main([*root_args, "inspect-db"]) == 0
    assert "vw_sales_overview" in capsys.readouterr().out
    assert (tmp_path / "outputs" / "reports" / "data_quality_report.xlsx").is_file()
    assert (tmp_path / "outputs" / "powerbi" / "fact_orders.csv").is_file()

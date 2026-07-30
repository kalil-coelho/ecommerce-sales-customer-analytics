"""Orquestração explícita do pipeline Raw → Silver → Gold → DuckDB."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from pathlib import Path
from uuid import uuid4

import pandas as pd

from ecommerce_analytics.analytics.customer import (
    build_abc_tables,
    build_cohort_retention,
    build_customer_summary,
    build_operational_funnel,
    build_rfm,
)
from ecommerce_analytics.config import Settings
from ecommerce_analytics.exports.exporter import export_all, export_layer
from ecommerce_analytics.generators.synthetic import generate_demo_data, write_raw_tables
from ecommerce_analytics.loaders.duckdb_loader import (
    execute_sql_file,
    list_tables_and_views,
    load_tables,
    query,
)
from ecommerce_analytics.logging_config import configure_logging
from ecommerce_analytics.metrics.kpis import build_monthly_kpis, build_sales_snapshot
from ecommerce_analytics.modeling.star import add_audit_facts, build_star_model
from ecommerce_analytics.pipeline_lifecycle import PipelineRunLifecycle
from ecommerce_analytics.quality.rules import (
    quality_summary,
    run_quality_checks_detailed,
)
from ecommerce_analytics.reports import write_executive_report, write_executive_summary
from ecommerce_analytics.transformers.cleaning import clean_all, read_raw_csvs


@dataclass(slots=True)
class PipelineResult:
    run_id: str
    raw_tables: dict[str, pd.DataFrame]
    silver_tables: dict[str, pd.DataFrame]
    gold_tables: dict[str, pd.DataFrame]
    quality_results: pd.DataFrame
    quality_occurrences: pd.DataFrame
    quarantine: pd.DataFrame
    pipeline_runs: pd.DataFrame
    stages: pd.DataFrame
    database_path: Path
    exports: dict[str, Path] = field(default_factory=dict)


class StageTracker:
    def __init__(self, run_id: str, logger: logging.Logger) -> None:
        self.run_id = run_id
        self.logger = logger
        self.rows: list[dict[str, object]] = []

    def run(self, name: str, function, *args, **kwargs):  # type: ignore[no-untyped-def]
        started = pd.Timestamp.now(tz="UTC")
        clock = time.perf_counter()
        self.logger.info("stage=%s status=started", name)
        try:
            result = function(*args, **kwargs)
        except Exception:
            duration = time.perf_counter() - clock
            self.rows.append(
                {
                    "run_id": self.run_id,
                    "stage_name": name,
                    "started_at": started,
                    "finished_at": pd.Timestamp.now(tz="UTC"),
                    "duration_seconds": round(duration, 4),
                    "status": "failed",
                    "rows_processed": 0,
                }
            )
            self.logger.error("stage=%s status=failed duration=%.3fs", name, duration)
            raise
        duration = time.perf_counter() - clock
        row_count = _result_rows(result)
        self.rows.append(
            {
                "run_id": self.run_id,
                "stage_name": name,
                "started_at": started,
                "finished_at": pd.Timestamp.now(tz="UTC"),
                "duration_seconds": round(duration, 4),
                "status": "success",
                "rows_processed": row_count,
            }
        )
        self.logger.info(
            "stage=%s status=success rows=%s duration=%.3fs", name, row_count, duration
        )
        return result

    def frame(self) -> pd.DataFrame:
        return pd.DataFrame(self.rows)


def _result_rows(result: object) -> int:
    if isinstance(result, pd.DataFrame):
        return len(result)
    if isinstance(result, dict):
        return sum(len(value) for value in result.values() if isinstance(value, pd.DataFrame))
    if isinstance(result, tuple):
        return sum(len(value) for value in result if isinstance(value, pd.DataFrame))
    if hasattr(result, "tables") and isinstance(result.tables, dict):
        return sum(len(value) for value in result.tables.values())
    return 0


def generate_demo(settings: Settings) -> dict[str, pd.DataFrame]:
    """Gera e persiste a camada Raw determinística."""
    settings.ensure_directories()
    tables = generate_demo_data(settings)
    write_raw_tables(tables, settings.raw_dir)
    return tables


def _previous_audit_tables(
    settings: Settings,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    if not settings.database_path.exists():
        return pd.DataFrame(), pd.DataFrame(), pd.DataFrame()
    try:
        objects = list_tables_and_views(settings.database_path)
        names = set(objects["table_name"])
        runs = (
            query(settings.database_path, "SELECT * FROM fact_pipeline_runs")
            if "fact_pipeline_runs" in names
            else pd.DataFrame()
        )
        runs = runs.drop(columns=["pipeline_run_key"], errors="ignore")
        quality = (
            query(settings.database_path, "SELECT * FROM fact_data_quality")
            if "fact_data_quality" in names
            else pd.DataFrame()
        )
        quality = quality.drop(columns=["data_quality_key"], errors="ignore")
        occurrences = (
            query(settings.database_path, "SELECT * FROM fact_data_quality_occurrences")
            if "fact_data_quality_occurrences" in names
            else pd.DataFrame()
        )
        return runs, quality, occurrences
    except Exception as exc:  # history is optional; the active run remains authoritative
        logging.getLogger("ecommerce_analytics").warning(
            "audit_history status=unavailable reason=%s", type(exc).__name__
        )
        return pd.DataFrame(), pd.DataFrame(), pd.DataFrame()


def _append_compatible(previous: pd.DataFrame, current: pd.DataFrame) -> pd.DataFrame:
    if previous.empty:
        return current.reset_index(drop=True)
    columns = list(dict.fromkeys([*previous.columns, *current.columns]))
    return pd.concat(
        [previous.reindex(columns=columns), current.reindex(columns=columns)],
        ignore_index=True,
    )


def _build_gold(model, settings: Settings) -> dict[str, pd.DataFrame]:  # type: ignore[no-untyped-def]
    fact_orders = model.facts["fact_orders"]
    fact_items = model.facts["fact_order_items"]
    fact_payments = model.facts["fact_payments"]
    fact_reviews = model.facts["fact_reviews"]
    rfm = build_rfm(
        fact_orders,
        model.dimensions["dim_customer"],
        bins=settings.rfm_bins,
    )
    customer_summary = build_customer_summary(fact_orders, rfm)
    cohorts = build_cohort_retention(fact_orders)
    abc = build_abc_tables(
        fact_orders,
        fact_items,
        model.dimensions,
        a_limit=settings.abc_a_limit,
        b_limit=settings.abc_b_limit,
    )
    funnel = build_operational_funnel(
        fact_orders,
        fact_items,
        fact_payments,
        fact_reviews,
        model.dimensions,
    )
    monthly = build_monthly_kpis(fact_orders, fact_reviews)
    snapshot = build_sales_snapshot(fact_orders, fact_reviews, customer_summary)
    return {
        "gold_monthly_kpis": monthly,
        "gold_sales_snapshot": snapshot,
        "gold_rfm": rfm,
        "gold_customer_summary": customer_summary,
        "gold_cohort_retention": cohorts,
        "gold_operational_funnel": funnel,
        **abc,
    }


def _run_pipeline_body(
    settings: Settings,
    *,
    run_id: str,
    pipeline_started: pd.Timestamp,
    logger: logging.Logger,
    generate_raw: bool = False,
    create_exports: bool = True,
) -> PipelineResult:
    """Executa todas as etapas e falha com contexto quando uma etapa não conclui."""
    tracker = StageTracker(run_id, logger)
    previous_runs, previous_quality, previous_occurrences = _previous_audit_tables(settings)
    if "run_id" in previous_runs:
        previous_runs = previous_runs.loc[~previous_runs["run_id"].astype(str).eq(run_id)]

    if generate_raw:
        raw_tables = tracker.run("generate_demo", generate_demo, settings)
    else:
        raw_tables = tracker.run("extract_raw", read_raw_csvs, settings.raw_dir)

    clean_result = tracker.run("clean_silver", clean_all, raw_tables)
    silver_tables = clean_result.tables
    quality_results, quality_occurrences = tracker.run(
        "validate_quality",
        run_quality_checks_detailed,
        raw_tables,
        silver_tables,
        clean_result.quarantine,
    )
    quality_results["run_id"] = run_id
    quality_occurrences["run_id"] = run_id
    quality_occurrences["occurrence_id"] = (
        run_id + "|" + quality_occurrences["occurrence_id"].astype(str)
    )
    tracker.run("write_silver", export_layer, silver_tables, settings.silver_dir)

    model = tracker.run("build_star_model", build_star_model, silver_tables)
    gold_tables = tracker.run("build_analytics", _build_gold, model, settings)
    tracker.run("write_gold", export_layer, gold_tables, settings.gold_dir)

    all_business_tables = {**model.tables, **gold_tables}
    schema_path = settings.project_root / "sql" / "schema.sql"
    views_path = settings.project_root / "sql" / "views.sql"
    tracker.run("create_schema", execute_sql_file, settings.database_path, schema_path)
    tracker.run("load_duckdb", load_tables, settings.database_path, all_business_tables)
    tracker.run("create_views", execute_sql_file, settings.database_path, views_path)

    exports: dict[str, Path] = {}
    if create_exports:
        exports = tracker.run(
            "export_outputs",
            export_all,
            all_business_tables,
            quality_results,
            clean_result.quarantine,
            report_dir=settings.report_dir,
            powerbi_dir=settings.powerbi_dir,
        )
    report_arguments = {
        "snapshot": gold_tables["gold_sales_snapshot"],
        "monthly": gold_tables["gold_monthly_kpis"],
        "rfm": gold_tables["gold_rfm"],
        "abc_categories": gold_tables["gold_abc_categories"],
        "funnel": gold_tables["gold_operational_funnel"],
        "quality_results": quality_results,
        "run_id": run_id,
        "period_start": model.facts["fact_orders"]["purchase_timestamp"].min(),
        "period_end": model.facts["fact_orders"]["purchase_timestamp"].max(),
    }
    tracker.run(
        "write_executive_report",
        write_executive_report,
        settings.project_root / "docs" / "executive_report.md",
        **report_arguments,
    )
    tracker.run(
        "write_insights_report",
        write_executive_report,
        settings.report_dir / "insights.md",
        **report_arguments,
    )
    tracker.run(
        "write_executive_summary",
        write_executive_summary,
        settings.report_dir / "executive_summary.md",
        snapshot=gold_tables["gold_sales_snapshot"],
        monthly=gold_tables["gold_monthly_kpis"],
        abc_categories=gold_tables["gold_abc_categories"],
        run_id=run_id,
        period_start=model.facts["fact_orders"]["purchase_timestamp"].min(),
        period_end=model.facts["fact_orders"]["purchase_timestamp"].max(),
    )

    finished = pd.Timestamp.now(tz="UTC")
    summary = quality_summary(quality_results)
    rows_processed = sum(len(frame) for frame in raw_tables.values())
    run_row = pd.DataFrame(
        [
            {
                "run_id": run_id,
                "started_at": pipeline_started,
                "finished_at": finished,
                "duration_seconds": round((finished - pipeline_started).total_seconds(), 4),
                "status": "success",
                "rows_processed": rows_processed,
                "rows_rejected": len(clean_result.quarantine),
                "quality_rules": summary["rules_total"],
                "quality_approval_rate": summary["approval_rate"],
            }
        ]
    )
    pipeline_runs = _append_compatible(previous_runs, run_row)
    quality_history = _append_compatible(previous_quality, quality_results)
    occurrence_history = _append_compatible(previous_occurrences, quality_occurrences)
    model = add_audit_facts(model, pipeline_runs, quality_history)
    stage_frame = tracker.frame()
    audit_tables = {
        "fact_pipeline_runs": model.facts["fact_pipeline_runs"],
        "fact_data_quality": model.facts["fact_data_quality"],
        "fact_data_quality_occurrences": occurrence_history,
        "data_quality_results": quality_history,
        "pipeline_runs": pipeline_runs,
        "gold_pipeline_stages": stage_frame,
        "quarantine": clean_result.quarantine,
        "silver_transformations": clean_result.transformations,
    }
    load_tables(settings.database_path, audit_tables)
    execute_sql_file(settings.database_path, views_path)
    if create_exports:
        export_layer(audit_tables, settings.gold_dir)
        export_all(
            {**all_business_tables, **audit_tables},
            quality_results,
            clean_result.quarantine,
            report_dir=settings.report_dir,
            powerbi_dir=settings.powerbi_dir,
        )
    logger.info(
        "pipeline status=success run_id=%s rows=%s rejected=%s duration=%.3fs",
        run_id,
        rows_processed,
        len(clean_result.quarantine),
        (finished - pipeline_started).total_seconds(),
    )
    return PipelineResult(
        run_id=run_id,
        raw_tables=raw_tables,
        silver_tables=silver_tables,
        gold_tables={**model.tables, **gold_tables, **audit_tables},
        quality_results=quality_results,
        quality_occurrences=quality_occurrences,
        quarantine=clean_result.quarantine,
        pipeline_runs=pipeline_runs,
        stages=stage_frame,
        database_path=settings.database_path,
        exports=exports,
    )


def run_pipeline(
    settings: Settings,
    *,
    generate_raw: bool = False,
    create_exports: bool = True,
) -> PipelineResult:
    """Executa o Pipeline com ciclo de vida observável e exceção preservada."""

    settings.ensure_directories()
    logger = configure_logging(settings.project_root, settings.log_level)
    run_id = f"RUN_{pd.Timestamp.now(tz='UTC'):%Y%m%dT%H%M%S}_{uuid4().hex[:8].upper()}"
    pipeline_started = pd.Timestamp.now(tz="UTC")
    lifecycle = PipelineRunLifecycle(settings.database_path, run_id, pipeline_started)
    lifecycle.start()
    try:
        return _run_pipeline_body(
            settings,
            run_id=run_id,
            pipeline_started=pipeline_started,
            logger=logger,
            generate_raw=generate_raw,
            create_exports=create_exports,
        )
    except Exception:
        try:
            lifecycle.finish("failed")
        except Exception:
            logger.exception(
                "pipeline_lifecycle status=failed persistence=unavailable run_id=%s",
                run_id,
            )
        raise

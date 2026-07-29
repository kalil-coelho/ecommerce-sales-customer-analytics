"""Fast tests for configuration, CLI parsing and pipeline bookkeeping."""

from __future__ import annotations

import logging

import pandas as pd
import pytest

from ecommerce_analytics.cli import _parser
from ecommerce_analytics.config import Settings, find_project_root, load_settings
from ecommerce_analytics.pipeline import (
    StageTracker,
    _append_compatible,
    _build_gold,
    _result_rows,
)


def test_settings_paths_are_scoped_to_project_root(tmp_path) -> None:
    settings = Settings(project_root=tmp_path)

    assert settings.raw_dir == tmp_path / "data" / "raw"
    assert settings.silver_dir == tmp_path / "data" / "silver"
    assert settings.gold_dir == tmp_path / "data" / "gold"
    assert settings.quarantine_dir == tmp_path / "data" / "quarantine"
    assert settings.database_path == tmp_path / "database" / "ecommerce_analytics.duckdb"
    assert settings.report_dir == tmp_path / "outputs" / "reports"
    assert settings.powerbi_dir == tmp_path / "outputs" / "powerbi"


def test_settings_creates_every_runtime_directory(tmp_path) -> None:
    settings = Settings(project_root=tmp_path)

    settings.ensure_directories()

    expected = [
        settings.raw_dir,
        settings.silver_dir,
        settings.gold_dir,
        settings.quarantine_dir,
        settings.database_path.parent,
        settings.report_dir,
        settings.powerbi_dir,
        settings.log_dir,
        tmp_path / "docs" / "images",
    ]
    assert all(path.is_dir() for path in expected)


def test_reduced_settings_preserve_reproducibility_options(tmp_path) -> None:
    original = Settings(
        project_root=tmp_path,
        seed=17,
        log_level="DEBUG",
        quality_error_limit=0.01,
    )

    reduced = original.reduced()

    assert reduced.seed == 17
    assert reduced.log_level == "DEBUG"
    assert reduced.quality_error_limit == 0.01
    assert reduced.customers == 240
    assert reduced.orders == 600
    assert reduced.products == 60
    assert reduced.categories == 12
    assert reduced.sellers == 20
    assert reduced.months == 8


def test_load_settings_reads_environment_overrides(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("ECOMMERCE_SEED", "123")
    monkeypatch.setenv("ECOMMERCE_CUSTOMERS", "321")
    monkeypatch.setenv("ECOMMERCE_ORDERS", "654")
    monkeypatch.setenv("ECOMMERCE_PRODUCTS", "44")
    monkeypatch.setenv("ECOMMERCE_SELLERS", "12")
    monkeypatch.setenv("ECOMMERCE_MONTHS", "7")
    monkeypatch.setenv("ECOMMERCE_LOG_LEVEL", "debug")

    settings = load_settings(tmp_path)

    assert settings.project_root == tmp_path.resolve()
    assert settings.seed == 123
    assert settings.customers == 321
    assert settings.orders == 654
    assert settings.products == 44
    assert settings.sellers == 12
    assert settings.months == 7
    assert settings.log_level == "DEBUG"


def test_find_project_root_walks_up_from_nested_directory(tmp_path) -> None:
    (tmp_path / "pyproject.toml").write_text("[project]\nname='fixture'\n", encoding="utf-8")
    nested = tmp_path / "one" / "two"
    nested.mkdir(parents=True)

    assert find_project_root(nested) == tmp_path.resolve()


@pytest.mark.parametrize(
    "command",
    [
        "generate-demo",
        "run-pipeline",
        "validate",
        "build-model",
        "export",
        "run-all",
        "inspect-db",
    ],
)
def test_cli_parser_accepts_every_documented_command(tmp_path, command: str) -> None:
    args = _parser().parse_args(["--project-root", str(tmp_path), "--small", command])

    assert args.project_root == tmp_path
    assert args.small
    assert args.command == command


def test_stage_tracker_records_successful_dataframe_stage() -> None:
    tracker = StageTracker("RUN_TEST", logging.getLogger("test.pipeline.success"))

    result = tracker.run("frame", lambda: pd.DataFrame({"id": [1, 2]}))
    row = tracker.frame().iloc[0]

    assert len(result) == 2
    assert row["run_id"] == "RUN_TEST"
    assert row["stage_name"] == "frame"
    assert row["status"] == "success"
    assert row["rows_processed"] == 2
    assert row["duration_seconds"] >= 0


def test_stage_tracker_records_failure_before_reraising() -> None:
    tracker = StageTracker("RUN_TEST", logging.getLogger("test.pipeline.failure"))

    def fail() -> None:
        raise ValueError("bad fixture")

    with pytest.raises(ValueError, match="bad fixture"):
        tracker.run("broken", fail)

    row = tracker.frame().iloc[0]
    assert row["stage_name"] == "broken"
    assert row["status"] == "failed"
    assert row["rows_processed"] == 0


def test_result_rows_understands_frames_mappings_and_models(star_model) -> None:
    assert _result_rows(pd.DataFrame({"id": [1, 2]})) == 2
    assert (
        _result_rows(
            {
                "one": pd.DataFrame({"id": [1]}),
                "two": pd.DataFrame({"id": [1, 2]}),
                "metadata": "ignored",
            }
        )
        == 3
    )
    assert _result_rows(star_model) == sum(len(frame) for frame in star_model.tables.values())
    assert _result_rows("not tabular") == 0


def test_append_compatible_retains_union_of_audit_columns() -> None:
    previous = pd.DataFrame([{"run_id": "OLD", "legacy": 1}])
    current = pd.DataFrame([{"run_id": "NEW", "quality_rate": 0.9}])

    result = _append_compatible(previous, current)

    assert result.columns.tolist() == ["run_id", "legacy", "quality_rate"]
    assert result["run_id"].tolist() == ["OLD", "NEW"]
    assert pd.isna(result.loc[0, "quality_rate"])
    assert pd.isna(result.loc[1, "legacy"])


def test_build_gold_component_produces_all_analytical_tables(star_model, tmp_path) -> None:
    gold = _build_gold(star_model, Settings(project_root=tmp_path))

    assert set(gold) == {
        "gold_monthly_kpis",
        "gold_sales_snapshot",
        "gold_rfm",
        "gold_customer_summary",
        "gold_cohort_retention",
        "gold_operational_funnel",
        "gold_abc_products",
        "gold_abc_categories",
        "gold_abc_customers",
    }
    assert all(isinstance(frame, pd.DataFrame) for frame in gold.values())
    assert all(not frame.empty for frame in gold.values())

"""Interface de linha de comando multiplataforma."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ecommerce_analytics.config import load_settings
from ecommerce_analytics.exceptions import EcommerceAnalyticsError
from ecommerce_analytics.exports.exporter import export_all
from ecommerce_analytics.loaders.duckdb_loader import (
    list_tables_and_views,
    query,
    read_table,
)
from ecommerce_analytics.pipeline import generate_demo, run_pipeline
from ecommerce_analytics.quality.rules import run_quality_checks
from ecommerce_analytics.transformers.cleaning import clean_all, read_raw_csvs


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ecommerce-analytics",
        description="Pipeline reproduzível de analytics para e-commerce sintético.",
    )
    parser.add_argument("--project-root", type=Path, default=None)
    parser.add_argument("--small", action="store_true", help="Usa volume reduzido.")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("generate-demo", help="Gera os CSVs sintéticos da camada Raw.")
    sub.add_parser("run-pipeline", help="Processa dados Raw já existentes.")
    sub.add_parser("validate", help="Executa limpeza e regras de qualidade.")
    sub.add_parser("build-model", help="Cria Silver, Gold, DuckDB e views.")
    sub.add_parser("export", help="Regenera exportações a partir do DuckDB.")
    sub.add_parser("run-all", help="Gera dados e executa todas as etapas.")
    sub.add_parser("inspect-db", help="Lista tabelas e views do DuckDB.")
    return parser


def _print_summary(result) -> None:  # type: ignore[no-untyped-def]
    print(f"run_id={result.run_id}")
    print(f"database={result.database_path.relative_to(result.database_path.parents[1])}")
    print(f"raw_rows={sum(len(frame) for frame in result.raw_tables.values())}")
    print(f"quarantine_rows={len(result.quarantine)}")
    print(f"quality_rules={len(result.quality_results)}")


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    settings = load_settings(args.project_root, small=args.small)
    try:
        if args.command == "generate-demo":
            tables = generate_demo(settings)
            print(f"generated_tables={len(tables)}")
            print(f"generated_rows={sum(len(frame) for frame in tables.values())}")
        elif args.command in {"run-pipeline", "build-model"}:
            _print_summary(run_pipeline(settings, generate_raw=False))
        elif args.command == "run-all":
            _print_summary(run_pipeline(settings, generate_raw=True))
        elif args.command == "validate":
            raw = read_raw_csvs(settings.raw_dir)
            cleaned = clean_all(raw)
            results = run_quality_checks(raw, cleaned.tables, cleaned.quarantine)
            print(results.groupby(["severity", "status"]).size().to_string())
            print(f"quarantine_rows={len(cleaned.quarantine)}")
        elif args.command == "inspect-db":
            print(list_tables_and_views(settings.database_path).to_string(index=False))
        elif args.command == "export":
            objects = list_tables_and_views(settings.database_path)
            table_names = objects.loc[
                objects["table_type"].astype(str).str.upper().eq("BASE TABLE"), "table_name"
            ]
            tables = {
                name: read_table(settings.database_path, name)
                for name in table_names
                if name.startswith(("dim_", "fact_", "gold_"))
            }
            quality = query(settings.database_path, "SELECT * FROM data_quality_results")
            quarantine = query(settings.database_path, "SELECT * FROM quarantine")
            export_all(
                tables,
                quality,
                quarantine,
                report_dir=settings.report_dir,
                powerbi_dir=settings.powerbi_dir,
            )
            print(f"exported_tables={len(tables)}")
        return 0
    except EcommerceAnalyticsError as exc:
        print(f"ERRO: {exc}", file=sys.stderr)
        return 2
    except (OSError, ValueError) as exc:
        print(
            f"ERRO: falha operacional em '{args.command}': {exc}. "
            "Revise a configuração e tente novamente.",
            file=sys.stderr,
        )
        return 3


if __name__ == "__main__":
    raise SystemExit(main())

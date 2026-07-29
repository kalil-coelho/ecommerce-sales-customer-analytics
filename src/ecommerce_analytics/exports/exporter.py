"""Exportações auditáveis para CSV, XLSX e Power BI."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

import pandas as pd
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo

from ecommerce_analytics.exceptions import ExportError

BLUE = "123047"
TEAL = "1F8A70"
LIGHT = "EAF2F5"
RED = "C84B4B"
WHITE = "FFFFFF"


def _latest_quality_snapshot(quality_results: pd.DataFrame) -> pd.DataFrame:
    """Seleciona a execução mais recente quando o histórico foi fornecido."""

    if quality_results.empty or "run_id" not in quality_results:
        return quality_results.copy()
    candidates = quality_results.loc[quality_results["run_id"].notna()].copy()
    if candidates.empty:
        return quality_results.copy()
    if "run_at" in candidates:
        run_at = pd.to_datetime(candidates["run_at"], errors="coerce", utc=True)
        latest_index = run_at.fillna(pd.Timestamp("1900-01-01", tz="UTC")).idxmax()
        latest_run_id = candidates.loc[latest_index, "run_id"]
    else:
        latest_run_id = candidates["run_id"].iloc[-1]
    snapshot = quality_results.loc[quality_results["run_id"].eq(latest_run_id)].copy()
    return snapshot.drop(columns=["data_quality_key"], errors="ignore")


def _excel_safe(frame: pd.DataFrame) -> pd.DataFrame:
    result = frame.copy()
    for column in result.columns:
        if isinstance(result[column].dtype, pd.DatetimeTZDtype):
            result[column] = result[column].dt.tz_convert("UTC").dt.tz_localize(None)
    return result


def export_layer(tables: Mapping[str, pd.DataFrame], directory: Path) -> dict[str, Path]:
    directory.mkdir(parents=True, exist_ok=True)
    paths: dict[str, Path] = {}
    for name, frame in tables.items():
        path = directory / f"{name}.parquet"
        frame.to_parquet(path, index=False)
        paths[name] = path
    return paths


def export_csvs(
    tables: Mapping[str, pd.DataFrame],
    directory: Path,
    *,
    prefix: str = "",
) -> dict[str, Path]:
    directory.mkdir(parents=True, exist_ok=True)
    paths: dict[str, Path] = {}
    for name, frame in tables.items():
        path = directory / f"{prefix}{name}.csv"
        frame.to_csv(path, index=False, encoding="utf-8-sig", date_format="%Y-%m-%d %H:%M:%S")
        paths[name] = path
    return paths


def _style_sheet(worksheet, *, table_name: str) -> None:  # type: ignore[no-untyped-def]
    worksheet.sheet_view.showGridLines = False
    worksheet.freeze_panes = "A2"
    worksheet.auto_filter.ref = worksheet.dimensions
    thin = Side(style="thin", color="D9E1E5")
    for cell in worksheet[1]:
        cell.fill = PatternFill("solid", fgColor=BLUE)
        cell.font = Font(color=WHITE, bold=True)
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = Border(bottom=thin)
    worksheet.row_dimensions[1].height = 24
    for column_cells in worksheet.iter_cols():
        values = [str(cell.value or "") for cell in column_cells[:200]]
        width = min(max(max((len(value) for value in values), default=8) + 2, 10), 36)
        worksheet.column_dimensions[get_column_letter(column_cells[0].column)].width = width
    if worksheet.max_row >= 2 and worksheet.max_column >= 1:
        table = Table(displayName=table_name, ref=worksheet.dimensions)
        table.tableStyleInfo = TableStyleInfo(
            name="TableStyleMedium2",
            showFirstColumn=False,
            showLastColumn=False,
            showRowStripes=True,
            showColumnStripes=False,
        )
        worksheet.add_table(table)
    header_map = {str(cell.value): cell.column for cell in worksheet[1]}
    preferred_widths = {
        "rule_id": 32,
        "rule_name": 28,
        "description": 52,
        "table_name": 18,
        "column_name": 24,
        "examples": 56,
        "run_id": 34,
        "source_table": 18,
        "reason": 28,
        "record_key": 28,
        "raw_example": 60,
    }
    for header, width in preferred_widths.items():
        column = header_map.get(header)
        if column:
            worksheet.column_dimensions[get_column_letter(column)].width = width
    wrap_headers = {"rule_name", "description", "examples", "raw_example"}
    wrap_columns = {header_map[header] for header in wrap_headers if header in header_map}
    if wrap_columns:
        for row in range(2, worksheet.max_row + 1):
            for column in range(1, worksheet.max_column + 1):
                worksheet.cell(row=row, column=column).alignment = Alignment(
                    vertical="top",
                    wrap_text=column in wrap_columns,
                )
            worksheet.row_dimensions[row].height = max(
                worksheet.row_dimensions[row].height or 15,
                42,
            )


def export_quality_workbook(
    quality_results: pd.DataFrame,
    quarantine: pd.DataFrame,
    path: Path,
) -> Path:
    """Cria workbook legível com resumo, regras e amostra de quarentena."""
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        quality_results = _latest_quality_snapshot(quality_results)
        summary = (
            quality_results.groupby(["severity", "status"], as_index=False)
            .agg(rules=("rule_id", "count"), occurrences=("occurrence_count", "sum"))
            .sort_values(["severity", "status"])
            .rename(
                columns={
                    "severity": "severidade",
                    "rules": "regras",
                    "occurrences": "ocorrencias",
                }
            )
        )
        with pd.ExcelWriter(path, engine="openpyxl") as writer:
            summary.to_excel(writer, sheet_name="Resumo", index=False)
            _excel_safe(quality_results).to_excel(writer, sheet_name="Regras", index=False)
            _excel_safe(quarantine.head(10_000)).to_excel(
                writer, sheet_name="Quarentena", index=False
            )
            workbook = writer.book
            for index, worksheet in enumerate(workbook.worksheets, start=1):
                _style_sheet(worksheet, table_name=f"QualityTable{index}")
            rules = workbook["Regras"]
            header_map = {cell.value: cell.column for cell in rules[1]}
            pct_column = header_map.get("affected_pct")
            if pct_column:
                for cell in rules.iter_cols(
                    min_col=pct_column,
                    max_col=pct_column,
                    min_row=2,
                    max_row=rules.max_row,
                ):
                    for item in cell:
                        item.number_format = "0.00%"
                rules.conditional_formatting.add(
                    f"{get_column_letter(pct_column)}2:"
                    f"{get_column_letter(pct_column)}{rules.max_row}",
                    ColorScaleRule(
                        start_type="min",
                        start_color="E7F4EF",
                        mid_type="percentile",
                        mid_value=50,
                        mid_color="FCE8A8",
                        end_type="max",
                        end_color=RED,
                    ),
                )
    except (OSError, ValueError, KeyError) as exc:
        raise ExportError(
            "Falha ao criar o relatório XLSX de qualidade. "
            "Feche o arquivo se estiver aberto e tente novamente."
        ) from exc
    return path


def export_all(
    tables: Mapping[str, pd.DataFrame],
    quality_results: pd.DataFrame,
    quarantine: pd.DataFrame,
    *,
    report_dir: Path,
    powerbi_dir: Path,
) -> dict[str, Path]:
    """Exporta tabelas de negócio e relatório de qualidade."""
    report_dir.mkdir(parents=True, exist_ok=True)
    powerbi_dir.mkdir(parents=True, exist_ok=True)
    exportable = {
        name: frame for name, frame in tables.items() if name.startswith(("dim_", "fact_", "gold_"))
    }
    paths = export_csvs(exportable, powerbi_dir)
    quality_snapshot = _latest_quality_snapshot(quality_results)
    paths["quality_csv"] = report_dir / "data_quality_results.csv"
    quality_snapshot.to_csv(paths["quality_csv"], index=False, encoding="utf-8-sig")
    paths["quarantine_csv"] = report_dir / "quarantine.csv"
    quarantine.to_csv(paths["quarantine_csv"], index=False, encoding="utf-8-sig")
    paths["quality_xlsx"] = export_quality_workbook(
        quality_snapshot,
        quarantine,
        report_dir / "data_quality_report.xlsx",
    )
    return paths

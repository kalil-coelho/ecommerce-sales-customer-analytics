"""Carga transacional das tabelas e views no DuckDB."""

from __future__ import annotations

import re
from collections.abc import Mapping
from contextlib import suppress
from pathlib import Path

import duckdb
import pandas as pd

from ecommerce_analytics.exceptions import DatabaseError

_SAFE_IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def quote_identifier(identifier: str) -> str:
    """Valida e delimita um identificador SQL que não pode ser parametrizado."""

    if not _SAFE_IDENTIFIER.fullmatch(identifier):
        raise DatabaseError(
            f"Nome de tabela inválido ou identificador SQL não permitido: {identifier!r}."
        )
    return f'"{identifier}"'


def connect(database_path: Path, *, read_only: bool = False) -> duckdb.DuckDBPyConnection:
    try:
        database_path.parent.mkdir(parents=True, exist_ok=True)
        return duckdb.connect(str(database_path), read_only=read_only)
    except (duckdb.Error, OSError) as exc:
        raise DatabaseError(
            "Não foi possível abrir o DuckDB na etapa de carga. "
            "Feche conexões concorrentes e verifique permissão no diretório do projeto."
        ) from exc


def load_tables(
    database_path: Path,
    tables: Mapping[str, pd.DataFrame],
) -> None:
    """Substitui tabelas dentro de uma única transação."""
    connection = connect(database_path)
    try:
        existing_views = connection.execute(
            """
            SELECT view_name
            FROM duckdb_views()
            WHERE schema_name = 'main' AND NOT internal
            ORDER BY view_name DESC
            """
        ).fetchall()
        for (view_name,) in existing_views:
            quoted_view = quote_identifier(str(view_name))
            # Identificador validado por allowlist; DuckDB não parametriza nomes.
            connection.execute(f"DROP VIEW IF EXISTS {quoted_view} CASCADE")  # nosec B608
        connection.execute("BEGIN TRANSACTION")
        for table_name, frame in tables.items():
            quoted_name = quote_identifier(table_name)
            connection.register("_incoming_frame", frame)
            # Identificador validado por allowlist; DuckDB não parametriza nomes.
            sql = f"CREATE OR REPLACE TABLE {quoted_name} AS SELECT * FROM _incoming_frame"  # nosec B608
            connection.execute(sql)
            connection.unregister("_incoming_frame")
        connection.execute("COMMIT")
    except (duckdb.Error, ValueError) as exc:
        with suppress(duckdb.Error):
            connection.execute("ROLLBACK")
        raise DatabaseError(
            "A carga no DuckDB falhou e foi revertida. "
            "Revise os tipos das tabelas Gold e execute novamente."
        ) from exc
    finally:
        connection.close()


def execute_sql_file(database_path: Path, sql_path: Path) -> None:
    if not sql_path.exists():
        raise DatabaseError(
            f"Script SQL obrigatório ausente: {sql_path.name}. "
            "Restaure o arquivo versionado e execute novamente."
        )
    script = sql_path.read_text(encoding="utf-8")
    connection = connect(database_path)
    try:
        connection.execute(script)
    except duckdb.Error as exc:
        raise DatabaseError(
            f"Falha ao executar {sql_path.name}. Verifique nomes de tabelas e colunas."
        ) from exc
    finally:
        connection.close()


def list_tables_and_views(database_path: Path) -> pd.DataFrame:
    connection = connect(database_path, read_only=True)
    try:
        return connection.execute(
            """
            SELECT table_name, table_type
            FROM information_schema.tables
            WHERE table_schema = 'main'
            ORDER BY table_type, table_name
            """
        ).fetchdf()
    finally:
        connection.close()


def query(database_path: Path, sql: str, parameters: list[object] | None = None) -> pd.DataFrame:
    connection = connect(database_path, read_only=True)
    try:
        return connection.execute(sql, parameters or []).fetchdf()
    except duckdb.Error as exc:
        raise DatabaseError(
            "A consulta DuckDB falhou. Confirme se o pipeline e as views foram criados."
        ) from exc
    finally:
        connection.close()


def read_table(database_path: Path, table_name: str) -> pd.DataFrame:
    """Lê uma tabela após validar seu identificador."""

    quoted_name = quote_identifier(table_name)
    # Identificador validado por allowlist; DuckDB não parametriza nomes.
    return query(database_path, f"SELECT * FROM {quoted_name}")  # nosec B608


def validate_expected_objects(
    database_path: Path,
    expected_tables: set[str],
    expected_views: set[str],
) -> dict[str, set[str]]:
    objects = list_tables_and_views(database_path)
    table_type = objects["table_type"].astype(str).str.upper()
    tables = set(objects.loc[table_type.eq("BASE TABLE"), "table_name"])
    views = set(objects.loc[table_type.eq("VIEW"), "table_name"])
    return {
        "missing_tables": expected_tables - tables,
        "missing_views": expected_views - views,
        "tables": tables,
        "views": views,
    }

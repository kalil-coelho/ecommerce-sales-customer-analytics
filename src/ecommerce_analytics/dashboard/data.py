"""Acesso seguro e pequeno ao DuckDB usado pelo dashboard."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pandas as pd

from ecommerce_analytics.dashboard.constants import EXPECTED_RELATIONS, OPTIONAL_RELATIONS

_SAFE_IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


class DashboardDataError(RuntimeError):
    """Erro de dados com mensagem adequada para a interface."""


def database_fingerprint(database_path: Path) -> tuple[int, int]:
    """Retorna uma assinatura barata para invalidação do cache."""

    path = database_path.resolve()
    if not path.is_file():
        raise DashboardDataError(
            "O banco analítico ainda não foi criado. Execute "
            "`python -m ecommerce_analytics.cli run-all` e tente novamente."
        )
    stat = path.stat()
    return stat.st_mtime_ns, stat.st_size


def _connect_read_only(database_path: Path) -> Any:
    """Abre uma conexão efêmera somente leitura."""

    try:
        import duckdb
    except ImportError as exc:  # pragma: no cover - depende do ambiente de execução
        raise DashboardDataError(
            "A dependência DuckDB não está instalada. Instale o projeto com `pip install -e .`."
        ) from exc

    try:
        return duckdb.connect(str(database_path.resolve()), read_only=True)
    except Exception as exc:
        raise DashboardDataError(
            "Não foi possível abrir o banco analítico em modo somente leitura. "
            "Confirme que o pipeline terminou e que o arquivo não está bloqueado."
        ) from exc


def discover_relations(database_path: Path) -> tuple[str, ...]:
    """Lista relações públicas presentes no banco sem expor schemas internos."""

    connection = _connect_read_only(database_path)
    try:
        rows = connection.execute(
            """
            SELECT table_name
            FROM information_schema.tables
            WHERE table_schema = 'main'
            ORDER BY table_name
            """
        ).fetchall()
    except Exception as exc:
        raise DashboardDataError(
            "O catálogo do DuckDB não pôde ser lido. Reexecute a etapa de modelagem."
        ) from exc
    finally:
        connection.close()
    return tuple(str(row[0]) for row in rows)


def read_relation(
    database_path: Path,
    relation: str,
    *,
    max_rows: int | None = None,
) -> pd.DataFrame:
    """Lê uma relação permitida; opcionalmente limita detalhes muito grandes."""

    allowed_relations = EXPECTED_RELATIONS + OPTIONAL_RELATIONS
    if relation not in allowed_relations or not _SAFE_IDENTIFIER.fullmatch(relation):
        raise DashboardDataError(f"Relação não permitida no dashboard: {relation!r}.")
    if max_rows is not None and max_rows <= 0:
        raise ValueError("max_rows deve ser positivo quando informado.")

    connection = _connect_read_only(database_path)
    limit_sql = "" if max_rows is None else f" LIMIT {int(max_rows)}"
    try:
        # Relação pertence à allowlist e passou pelo regex; DuckDB não parametriza nomes.
        sql = f'SELECT * FROM "{relation}"{limit_sql}'  # nosec B608
        return connection.execute(sql).fetchdf()
    except Exception as exc:
        raise DashboardDataError(
            f"A relação `{relation}` existe, mas não pôde ser consultada. "
            "Reexecute o pipeline e valide o schema Gold."
        ) from exc
    finally:
        connection.close()

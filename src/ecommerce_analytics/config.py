"""Configuração centralizada e caminhos relativos ao projeto."""

from __future__ import annotations

import os
from dataclasses import dataclass, replace
from pathlib import Path


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    return int(raw) if raw else default


def _env_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    return float(raw) if raw else default


@dataclass(frozen=True, slots=True)
class Settings:
    """Parâmetros reproduzíveis do pipeline."""

    project_root: Path
    seed: int = 20250723
    customers: int = 6_000
    orders: int = 12_000
    products: int = 400
    categories: int = 20
    sellers: int = 80
    months: int = 18
    log_level: str = "INFO"
    rfm_bins: int = 5
    abc_a_limit: float = 0.80
    abc_b_limit: float = 0.95
    quality_error_limit: float = 0.05

    def __post_init__(self) -> None:
        counts = (
            self.customers,
            self.orders,
            self.products,
            self.categories,
            self.sellers,
            self.months,
        )
        if any(value <= 0 for value in counts):
            raise ValueError("Volumes e meses precisam ser inteiros positivos.")
        if not 0 < self.abc_a_limit < self.abc_b_limit < 1:
            raise ValueError("Limites ABC devem respeitar 0 < A < B < 1.")
        if self.rfm_bins < 2:
            raise ValueError("RFM requer ao menos dois níveis de pontuação.")

    @property
    def data_dir(self) -> Path:
        return self.project_root / "data"

    @property
    def raw_dir(self) -> Path:
        return self.data_dir / "raw"

    @property
    def silver_dir(self) -> Path:
        return self.data_dir / "silver"

    @property
    def gold_dir(self) -> Path:
        return self.data_dir / "gold"

    @property
    def quarantine_dir(self) -> Path:
        return self.data_dir / "quarantine"

    @property
    def database_path(self) -> Path:
        return self.project_root / "database" / "ecommerce_analytics.duckdb"

    @property
    def report_dir(self) -> Path:
        return self.project_root / "outputs" / "reports"

    @property
    def powerbi_dir(self) -> Path:
        return self.project_root / "outputs" / "powerbi"

    @property
    def log_dir(self) -> Path:
        return self.project_root / "outputs" / "logs"

    def ensure_directories(self) -> None:
        for directory in (
            self.raw_dir,
            self.silver_dir,
            self.gold_dir,
            self.quarantine_dir,
            self.database_path.parent,
            self.report_dir,
            self.powerbi_dir,
            self.log_dir,
            self.project_root / "docs" / "images",
        ):
            directory.mkdir(parents=True, exist_ok=True)

    def reduced(self) -> Settings:
        """Configuração rápida, usada por testes e smoke checks."""
        return replace(
            self,
            customers=240,
            orders=600,
            products=60,
            categories=12,
            sellers=20,
            months=8,
        )


def find_project_root(start: Path | None = None) -> Path:
    """Localiza o primeiro diretório ancestral com ``pyproject.toml``."""
    candidate = (start or Path.cwd()).resolve()
    for directory in (candidate, *candidate.parents):
        if (directory / "pyproject.toml").exists():
            return directory
    module_root = Path(__file__).resolve().parents[2]
    if (module_root / "pyproject.toml").exists():
        return module_root
    return candidate


def load_settings(project_root: Path | None = None, *, small: bool = False) -> Settings:
    root = (project_root or find_project_root()).resolve()
    settings = Settings(
        project_root=root,
        seed=_env_int("ECOMMERCE_SEED", 20250723),
        customers=_env_int("ECOMMERCE_CUSTOMERS", 6_000),
        orders=_env_int("ECOMMERCE_ORDERS", 12_000),
        products=_env_int("ECOMMERCE_PRODUCTS", 400),
        categories=_env_int("ECOMMERCE_CATEGORIES", 20),
        sellers=_env_int("ECOMMERCE_SELLERS", 80),
        months=_env_int("ECOMMERCE_MONTHS", 18),
        log_level=os.getenv("ECOMMERCE_LOG_LEVEL", "INFO").upper(),
        rfm_bins=_env_int("ECOMMERCE_RFM_BINS", 5),
        abc_a_limit=_env_float("ECOMMERCE_ABC_A_LIMIT", 0.80),
        abc_b_limit=_env_float("ECOMMERCE_ABC_B_LIMIT", 0.95),
        quality_error_limit=_env_float("ECOMMERCE_QUALITY_ERROR_LIMIT", 0.05),
    )
    return settings.reduced() if small else settings

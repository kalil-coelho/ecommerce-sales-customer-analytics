"""Ferramentas reproduzíveis de analytics para e-commerce sintético."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("ecommerce-sales-customer-analytics")
except PackageNotFoundError:
    __version__ = "1.0.0"

__all__ = ["__version__"]

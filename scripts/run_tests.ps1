$ErrorActionPreference = "Stop"
ruff check .
pytest --cov=ecommerce_analytics --cov-report=term-missing --cov-report=html

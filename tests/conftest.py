"""Small, deterministic fixtures shared by the analytics test suite."""

from __future__ import annotations

from collections.abc import Mapping

import pandas as pd
import pytest

from ecommerce_analytics.modeling.star import StarModel, build_star_model
from ecommerce_analytics.transformers.cleaning import CleanResult, clean_all


def _copy_tables(tables: Mapping[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    return {name: frame.copy(deep=True) for name, frame in tables.items()}


@pytest.fixture
def raw_tables() -> dict[str, pd.DataFrame]:
    """A valid four-order Raw layer with repeat, late and cancelled orders."""
    return {
        "customers": pd.DataFrame(
            [
                {
                    "customer_id": "c1",
                    "customer_city": "  São   Paulo ",
                    "customer_state": "São Paulo",
                },
                {
                    "customer_id": "c2",
                    "customer_city": "Rio de Janeiro",
                    "customer_state": "RJ",
                },
            ]
        ),
        "orders": pd.DataFrame(
            [
                {
                    "order_id": "o1",
                    "customer_id": "c1",
                    "order_status": "Entregue",
                    "sales_channel": "web",
                    "purchase_timestamp": "2025-01-05 10:00:00",
                    "approved_at": "2025-01-05 11:00:00",
                    "shipped_at": "2025-01-06 08:00:00",
                    "delivered_at": "2025-01-08 10:00:00",
                    "estimated_delivery_date": "2025-01-09 00:00:00",
                    "coupon_discount": "R$ 5,00",
                    "order_total": "100,00",
                },
                {
                    "order_id": "o2",
                    "customer_id": "c1",
                    "order_status": "DELIVERED",
                    "sales_channel": "mobile_app",
                    "purchase_timestamp": "2025-02-10 09:00:00",
                    "approved_at": "2025-02-10 10:00:00",
                    "shipped_at": "2025-02-11 08:00:00",
                    "delivered_at": "2025-02-15 09:00:00",
                    "estimated_delivery_date": "2025-02-13 09:00:00",
                    "coupon_discount": "0",
                    "order_total": "220.00",
                },
                {
                    "order_id": "o3",
                    "customer_id": "c2",
                    "order_status": "cancelado",
                    "sales_channel": "marketplace",
                    "purchase_timestamp": "2025-02-20 12:00:00",
                    "approved_at": None,
                    "shipped_at": None,
                    "delivered_at": None,
                    "estimated_delivery_date": None,
                    "coupon_discount": "0",
                    "order_total": "70",
                },
                {
                    "order_id": "o4",
                    "customer_id": "c2",
                    "order_status": "delivered",
                    "sales_channel": "web",
                    "purchase_timestamp": "2025-03-03 14:00:00",
                    "approved_at": "2025-03-03 15:00:00",
                    "shipped_at": "2025-03-04 09:00:00",
                    "delivered_at": "2025-03-06 14:00:00",
                    "estimated_delivery_date": "2025-03-07 14:00:00",
                    "coupon_discount": "0",
                    "order_total": "35",
                },
            ]
        ),
        "order_items": pd.DataFrame(
            [
                {
                    "order_id": "o1",
                    "order_item_id": "1",
                    "product_id": "p1",
                    "seller_id": "s1",
                    "quantity": "2",
                    "unit_price": "50,00",
                    "cost_value": "20,00",
                    "freight_value": "10,00",
                    "discount_value": "5,00",
                },
                {
                    "order_id": "o2",
                    "order_item_id": "1",
                    "product_id": "p2",
                    "seller_id": "s1",
                    "quantity": "1",
                    "unit_price": "200.00",
                    "cost_value": "100.00",
                    "freight_value": "20.00",
                    "discount_value": "0",
                },
                {
                    "order_id": "o3",
                    "order_item_id": "1",
                    "product_id": "p1",
                    "seller_id": "s2",
                    "quantity": "1",
                    "unit_price": "70",
                    "cost_value": "30",
                    "freight_value": "0",
                    "discount_value": "0",
                },
                {
                    "order_id": "o4",
                    "order_item_id": "1",
                    "product_id": "p3",
                    "seller_id": "s2",
                    "quantity": "1",
                    "unit_price": "30",
                    "cost_value": "10",
                    "freight_value": "5",
                    "discount_value": "0",
                },
            ]
        ),
        "products": pd.DataFrame(
            [
                {
                    "product_id": "p1",
                    "product_name": "Café Premium",
                    "category_id": "cat1",
                    "list_price": "70",
                    "unit_cost": "20",
                },
                {
                    "product_id": "p2",
                    "product_name": "Fone",
                    "category_id": "cat2",
                    "list_price": "220",
                    "unit_cost": "100",
                },
                {
                    "product_id": "p3",
                    "product_name": "Item sem categoria",
                    "category_id": None,
                    "list_price": "35",
                    "unit_cost": "10",
                },
            ]
        ),
        "categories": pd.DataFrame(
            [
                {"category_id": "cat1", "category_name": "café_e_chá"},
                {"category_id": "cat2", "category_name": "ELETRÔNICOS"},
            ]
        ),
        "sellers": pd.DataFrame(
            [
                {
                    "seller_id": "s1",
                    "seller_city": "Campinas",
                    "seller_state": "SP",
                },
                {
                    "seller_id": "s2",
                    "seller_city": "Niterói",
                    "seller_state": "Rio de Janeiro",
                },
            ]
        ),
        "payments": pd.DataFrame(
            [
                {
                    "payment_id": "pay1",
                    "order_id": "o1",
                    "payment_type": " PIX ",
                    "installments": "1",
                    "payment_value": "R$ 100,00",
                },
                {
                    "payment_id": "pay2",
                    "order_id": "o2",
                    "payment_type": "Credit_Card",
                    "installments": "2",
                    "payment_value": "220.00",
                },
                {
                    "payment_id": "pay4",
                    "order_id": "o4",
                    "payment_type": "boleto",
                    "installments": "1",
                    "payment_value": "35",
                },
            ]
        ),
        "reviews": pd.DataFrame(
            [
                {
                    "review_id": "r1",
                    "order_id": "o1",
                    "review_score": "5",
                    "review_created_at": "2025-01-09",
                },
                {
                    "review_id": "r2",
                    "order_id": "o2",
                    "review_score": "2",
                    "review_created_at": "2025-02-16",
                },
                {
                    "review_id": "r4",
                    "order_id": "o4",
                    "review_score": "4",
                    "review_created_at": "2025-03-07",
                },
            ]
        ),
        "returns": pd.DataFrame(
            [
                {
                    "return_id": "ret1",
                    "order_id": "o2",
                    "order_item_id": "1",
                    "return_date": "2025-02-20",
                    "return_reason": "produto_danificado",
                    "return_quantity": "1",
                    "refund_amount": "50,00",
                    "return_status": "completed",
                }
            ]
        ),
        "geography": pd.DataFrame(
            [
                {
                    "geography_id": "geo_sp",
                    "state_code": "SP",
                    "state_name": "São Paulo",
                    "region": "Sudeste",
                },
                {
                    "geography_id": "geo_rj",
                    "state_code": "RJ",
                    "state_name": "Rio de Janeiro",
                    "region": "Sudeste",
                },
            ]
        ),
    }


@pytest.fixture
def clean_result(raw_tables: dict[str, pd.DataFrame]) -> CleanResult:
    return clean_all(_copy_tables(raw_tables))


@pytest.fixture
def silver_tables(clean_result: CleanResult) -> dict[str, pd.DataFrame]:
    return _copy_tables(clean_result.tables)


@pytest.fixture
def star_model(silver_tables: dict[str, pd.DataFrame]) -> StarModel:
    return build_star_model(silver_tables)

"""Contrato de apresentação em português do Brasil."""

from __future__ import annotations

from datetime import date, datetime

import pandas as pd

from ecommerce_analytics.dashboard.formatting import (
    format_brl,
    format_date,
    format_datetime,
    format_duration,
    format_integer,
    format_number,
    format_percent,
    format_percentage_points,
    localize_dataframe,
    localize_value,
)


def test_currency_scalar_series_negative_zero_and_null() -> None:
    assert format_brl(1_915_902.51) == "R$ 1.915.902,51"
    assert format_brl(-51_173.71) == "R$ -51.173,71"
    assert format_brl(0) == "R$ 0,00"
    assert format_brl(None) == "—"
    formatted = format_brl(pd.Series([1_915_902.51, None]))
    assert isinstance(formatted, pd.Series)
    assert formatted.tolist() == ["R$ 1.915.902,51", "—"]


def test_percentage_percentage_points_integer_and_decimal() -> None:
    assert format_percent(0.3859, decimals=2) == "38,59%"
    assert format_percent(38.59, decimals=2, input_is_fraction=False) == "38,59%"
    assert format_percentage_points(0.002, decimals=2) == "+0,20 p.p."
    assert format_integer(11_998) == "11.998"
    assert format_number(3.696595, decimals=2) == "3,70"


def test_date_datetime_and_human_duration() -> None:
    assert format_date(date(2026, 7, 29)) == "29/07/2026"
    assert format_datetime(datetime(2026, 7, 29, 18, 47, 27)) == "29/07/2026 18:47"
    assert format_duration(6.2) == "6,2 s"
    assert format_duration(92) == "1 min 32 s"
    assert format_duration(3665) == "1 h 1 min 5 s"
    assert format_duration(None) == "—"


def test_categorical_values_are_localized_without_mutating_source() -> None:
    values = {
        "mobile_app": "Aplicativo",
        "web": "Web",
        "marketplace": "Marketplace",
        "social_commerce": "Comércio social",
        "credit_card": "Cartão de crédito",
        "debit_card": "Cartão de débito",
        "boleto": "Boleto",
        "voucher": "Voucher",
        "success": "Concluído",
        "failed": "Falhou",
        "passed": "Aprovado",
        "delivered": "Entregue",
        "shipped": "Enviado",
        "approved": "Aprovado",
        "canceled": "Cancelado",
        "warning": "Aviso",
        "error": "Erro",
        "critical": "Crítico",
        "info": "Informativo",
    }
    for physical, expected in values.items():
        assert localize_value(physical) == expected
        assert physical in values


def test_table_labels_formats_and_ids_are_preserved() -> None:
    source = pd.DataFrame(
        {
            "order_id": ["100045"],
            "customer_id": ["000123"],
            "sales_channel": ["mobile_app"],
            "payment_type": ["credit_card"],
            "order_status": ["delivered"],
            "recognized_revenue": [1_915_902.51],
            "cancellation_rate": [0.073],
            "review_score": [3.696595],
            "purchase_date": [pd.Timestamp("2026-07-29")],
            "quarantined_flag": [True],
        }
    )

    localized = localize_dataframe(source)

    assert source.iloc[0].to_dict() == {
        "order_id": "100045",
        "customer_id": "000123",
        "sales_channel": "mobile_app",
        "payment_type": "credit_card",
        "order_status": "delivered",
        "recognized_revenue": 1_915_902.51,
        "cancellation_rate": 0.073,
        "review_score": 3.696595,
        "purchase_date": pd.Timestamp("2026-07-29"),
        "quarantined_flag": True,
    }
    assert localized.iloc[0].to_dict() == {
        "Pedido": "100045",
        "ID do cliente": "000123",
        "Canal de venda": "Aplicativo",
        "Meio de pagamento": "Cartão de crédito",
        "Status do pedido": "Entregue",
        "Receita reconhecida": "R$ 1.915.902,51",
        "Taxa de cancelamento": "7,3%",
        "Nota da avaliação": "3,70",
        "Data da compra": "29/07/2026",
        "Em quarentena": "Em quarentena",
    }


def test_pipeline_stage_label_is_only_a_visual_translation() -> None:
    physical = "validate_quality"

    assert localize_value(physical) == "Validação de qualidade"
    assert physical == "validate_quality"

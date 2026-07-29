"""Formatação pt-BR e exportações do dashboard."""

from __future__ import annotations

from datetime import date, datetime

import pandas as pd

VALUE_LABELS = {
    "credit_card": "Cartão de crédito",
    "debit_card": "Cartão de débito",
    "boleto": "Boleto",
    "voucher": "Voucher",
    "web": "Site",
    "mobile_app": "Aplicativo",
    "social_commerce": "Comércio social",
    "marketplace": "Marketplace",
    "delivered": "Entregue",
    "shipped": "Enviado",
    "approved": "Aprovado",
    "processing": "Em processamento",
    "canceled": "Cancelado",
    "cancelled": "Cancelado",
    "pending": "Pendente",
    "success": "Concluído",
    "failed": "Reprovado",
    "passed": "Aprovado",
    "warning": "Atenção",
    "critical": "Crítica",
    "error": "Erro",
    "info": "Informação",
}

COLUMN_LABELS = {
    "order_id": "Pedido",
    "purchase_date": "Data da compra",
    "year_month": "Mês",
    "category_name": "Categoria",
    "subcategory_name": "Subcategoria",
    "seller_name": "Vendedor",
    "state_code": "UF",
    "region": "Região",
    "order_status": "Status do pedido",
    "sales_channel": "Canal de venda",
    "payment_type": "Meio de pagamento",
    "rfm_segment": "Segmento de cliente",
    "recognized_revenue": "Receita reconhecida",
    "net_revenue": "Receita líquida",
    "gross_margin": "Lucro bruto",
    "margin_amount": "Lucro bruto",
    "recognized_margin_amount": "Lucro reconhecido",
    "cost_amount": "Custo dos produtos vendidos",
    "recognized_cost_amount": "Custo reconhecido",
    "refund_amount": "Valor reembolsado",
    "gross_margin_rate": "Margem bruta %",
    "recognized_margin_pct": "Margem reconhecida %",
    "valid_order_count": "Pedidos válidos",
    "average_ticket": "Ticket médio",
    "customer_count": "Clientes",
    "review_count": "Avaliações",
    "average_review_score": "Nota média",
    "delivery_days": "Prazo de entrega (dias)",
    "on_time_delivery_rate": "Entregas no prazo",
    "run_id": "Execução",
    "occurrence_id": "Ocorrência",
    "rule_code": "Código da regra",
    "rule_id": "Código da regra",
    "rule_name": "Regra",
    "severity": "Severidade",
    "entity": "Entidade",
    "record_id": "Registro físico",
    "source_row_index": "Linha de origem",
    "column_name": "Coluna",
    "observed_value": "Valor observado",
    "message": "Mensagem",
    "action_taken": "Ação tomada",
    "quarantined_flag": "Em quarentena",
    "detected_at": "Detectado em",
    "occurrence_count": "Ocorrências",
    "affected_pct": "Percentual afetado",
    "table_name": "Tabela",
    "run_at": "Executada em",
    "status": "Status",
    "stage_name": "Etapa",
    "duration_seconds": "Duração (s)",
    "metric": "Métrica",
    "value": "Valor",
    "formula": "Fórmula",
    "numerator": "Numerador",
    "denominator": "Denominador",
    "source": "Fonte",
    "filters": "Filtros",
    "grain": "Granularidade",
    "dashboard_name": "Nome no dashboard",
}


def localize_dataframe(frame: pd.DataFrame) -> pd.DataFrame:
    """Prepara uma cópia legível para exibição, sem alterar o download físico."""

    visible = frame.drop(
        columns=[column for column in frame.columns if str(column).endswith("_key")],
        errors="ignore",
    ).copy()
    for column in visible.select_dtypes(include=["object", "string"]).columns:
        visible[column] = visible[column].map(
            lambda value: (
                VALUE_LABELS.get(str(value).strip().casefold(), value)
                if not pd.isna(value)
                else value
            )
        )
    return visible.rename(columns=lambda column: COLUMN_LABELS.get(str(column), str(column)))


def format_brl(value: float | int | None, *, decimals: int = 2) -> str:
    """Formata valor monetário sem depender da locale do sistema."""

    if value is None or pd.isna(value):
        return "—"
    rendered = f"{float(value):,.{decimals}f}"
    rendered = rendered.replace(",", "\0").replace(".", ",").replace("\0", ".")
    return f"R$ {rendered}"


def format_number(value: float | int | None, *, decimals: int = 0) -> str:
    """Formata número com separadores brasileiros."""

    if value is None or pd.isna(value):
        return "—"
    rendered = f"{float(value):,.{decimals}f}"
    return rendered.replace(",", "\0").replace(".", ",").replace("\0", ".")


def format_percent(
    value: float | int | None,
    *,
    decimals: int = 1,
    input_is_fraction: bool = True,
) -> str:
    """Formata percentual; por padrão recebe proporção entre zero e um."""

    if value is None or pd.isna(value):
        return "—"
    numeric = float(value) * (100 if input_is_fraction else 1)
    return f"{format_number(numeric, decimals=decimals)}%"


def format_percentage_points(
    value: float | int | None,
    *,
    decimals: int = 1,
    include_sign: bool = True,
) -> str:
    """Formata variação de proporção como pontos percentuais."""

    if value is None or pd.isna(value):
        return "—"
    numeric = float(value) * 100
    sign = "+" if include_sign and numeric > 0 else ""
    return f"{sign}{format_number(numeric, decimals=decimals)} p.p."


def format_delta_percent(value: float | int | None, *, decimals: int = 1) -> str:
    """Formata uma variação relativa, preservando o sinal positivo."""

    if value is None or pd.isna(value):
        return "—"
    sign = "+" if float(value) > 0 else ""
    return f"{sign}{format_percent(value, decimals=decimals)}"


def format_date(value: date | datetime | pd.Timestamp | str | None) -> str:
    """Formata uma data no padrão curto brasileiro."""

    if value is None or pd.isna(value):
        return "—"
    parsed = pd.to_datetime(value, errors="coerce")
    if pd.isna(parsed):
        return "—"
    return parsed.strftime("%d/%m/%Y")


def format_datetime(value: date | datetime | pd.Timestamp | str | None) -> str:
    """Formata data e hora sem depender da configuração regional do sistema."""

    if value is None or pd.isna(value):
        return "—"
    parsed = pd.to_datetime(value, errors="coerce")
    if pd.isna(parsed):
        return "—"
    return parsed.strftime("%d/%m/%Y %H:%M")


def format_duration(seconds: float | int | None) -> str:
    """Produz duração compacta e legível."""

    if seconds is None or pd.isna(seconds):
        return "—"
    total_seconds = max(0, round(float(seconds)))
    minutes, remaining_seconds = divmod(total_seconds, 60)
    hours, remaining_minutes = divmod(minutes, 60)
    if hours:
        return f"{hours}h {remaining_minutes:02d}min"
    if minutes:
        return f"{minutes}min {remaining_seconds:02d}s"
    return f"{remaining_seconds}s"


def dataframe_to_csv(frame: pd.DataFrame) -> bytes:
    """Exporta CSV amigável ao Excel, preservando acentos."""

    return frame.to_csv(index=False, sep=";", encoding="utf-8-sig").encode("utf-8-sig")

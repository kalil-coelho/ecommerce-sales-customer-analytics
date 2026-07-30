"""Formatação pt-BR e exportações do dashboard."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

import pandas as pd

VALUE_LABELS = {
    "credit_card": "Cartão de crédito",
    "debit_card": "Cartão de débito",
    "boleto": "Boleto",
    "voucher": "Voucher",
    "web": "Web",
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
    "failed": "Falhou",
    "running": "Em execução",
    "partial": "Parcial",
    "passed": "Aprovado",
    "warning": "Aviso",
    "critical": "Crítico",
    "error": "Erro",
    "info": "Informativo",
    "true": "Sim",
    "false": "Não",
    "generate_demo": "Geração dos dados sintéticos",
    "clean_silver": "Transformação Silver",
    "validate_quality": "Validação de qualidade",
    "write_silver": "Gravação da camada Silver",
    "build_star_model": "Construção do modelo dimensional",
    "build_analytics": "Construção das análises",
    "write_gold": "Gravação da camada Gold",
    "create_schema": "Criação do schema",
    "load_duckdb": "Carga no DuckDB",
    "create_views": "Criação das views",
    "export_outputs": "Geração das exportações",
    "write_executive_report": "Geração do relatório executivo",
    "write_insights_report": "Geração do relatório de insights",
    "write_executive_summary": "Geração do resumo executivo",
}

COLUMN_LABELS = {
    "order_id": "Pedido",
    "purchase_date": "Data da compra",
    "year_month": "Mês",
    "month_start": "Mês",
    "analysis_month": "Mês da análise",
    "cohort_month": "Mês da coorte",
    "activity_month": "Mês de atividade",
    "month_number": "Mês relativo",
    "cohort_size": "Tamanho da coorte",
    "active_customers": "Clientes ativos",
    "retention_rate": "Taxa de retenção",
    "cohort_revenue": "Receita da coorte",
    "category_name": "Categoria",
    "subcategory_name": "Subcategoria",
    "seller_name": "Vendedor",
    "state_code": "UF",
    "region": "Região",
    "order_status": "Status do pedido",
    "sales_channel": "Canal de venda",
    "payment_type": "Meio de pagamento",
    "rfm_segment": "Segmento RFM",
    "segment": "Segmento RFM",
    "product_id": "ID do produto",
    "product_name": "Produto",
    "customer_id": "ID do cliente",
    "review_id": "Avaliação",
    "review_score": "Nota da avaliação",
    "approved_at": "Data da aprovação",
    "shipped_at": "Data do envio",
    "delivered_at": "Data da entrega",
    "return_date": "Data da devolução",
    "seller_id": "ID do vendedor",
    "gross_revenue": "Receita bruta",
    "recognized_revenue": "Receita reconhecida",
    "net_revenue": "Receita líquida",
    "gross_margin": "Lucro bruto",
    "margin_amount": "Lucro bruto",
    "recognized_margin_amount": "Lucro reconhecido",
    "cost_amount": "Custo dos produtos vendidos",
    "recognized_cost_amount": "Custo reconhecido",
    "refund_amount": "Valor reembolsado",
    "recognized_refund_amount": "Valor reembolsado reconhecido",
    "recognized_profit": "Lucro reconhecido",
    "recognized_margin": "Margem reconhecida",
    "gross_margin_rate": "Margem bruta %",
    "recognized_margin_pct": "Margem reconhecida %",
    "valid_order_count": "Pedidos válidos",
    "created_orders": "Pedidos criados",
    "valid_orders": "Pedidos válidos",
    "orders": "Pedidos",
    "customers": "Clientes",
    "quantity": "Quantidade",
    "quantity_sold": "Quantidade vendida",
    "average_ticket": "Ticket médio",
    "customer_count": "Clientes",
    "review_count": "Avaliações",
    "average_review_score": "Nota média",
    "delivery_days": "Prazo de entrega (dias)",
    "on_time_delivery_rate": "Entregas no prazo",
    "returned_order_rate": "Taxa de devolução",
    "return_rate": "Taxa de devolução",
    "cancellation_rate": "Taxa de cancelamento",
    "margin_pct": "Margem bruta %",
    "reviewed_orders": "Pedidos avaliados",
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
    "started_at": "Iniciada em",
    "finished_at": "Finalizada em",
    "ended_at": "Finalizada em",
    "rows_read": "Linhas lidas",
    "rows_processed": "Linhas processadas",
    "rows_rejected": "Linhas rejeitadas",
    "warning_count": "Alertas",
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

MONEY_COLUMNS = {
    "gross_revenue",
    "net_revenue",
    "recognized_revenue",
    "refund_amount",
    "recognized_refund_amount",
    "margin_amount",
    "recognized_margin_amount",
    "cost_amount",
    "recognized_cost_amount",
    "average_ticket",
    "avg_ticket",
    "cohort_revenue",
    "monetary_value",
}
PERCENT_FRACTION_COLUMNS = {
    "return_rate",
    "returned_order_rate",
    "cancellation_rate",
    "retention_rate",
    "margin_pct",
    "recognized_margin_pct",
    "affected_pct",
    "rule_approval_rate",
    "negative_review_rate",
    "on_time_delivery_rate",
    "late_delivery_rate",
}
PERCENT_SCALED_COLUMNS = {
    "conversion_from_previous_pct",
    "conversion_from_start_pct",
    "affected_percentage",
}
INTEGER_COLUMNS = {
    "orders",
    "created_orders",
    "valid_orders",
    "valid_order_count",
    "customers",
    "active_customers",
    "cohort_size",
    "quantity",
    "quantity_sold",
    "review_count",
    "reviewed_orders",
    "occurrence_count",
    "rows_read",
    "rows_processed",
    "rows_rejected",
    "warning_count",
    "source_row_index",
}
DECIMAL_COLUMNS = {
    "review_score",
    "average_review_score",
    "avg_review_score",
    "delivery_days",
    "delay_days",
}
DATE_COLUMNS = {
    "purchase_date",
    "return_date",
    "cohort_month",
    "activity_month",
    "month_start",
    "analysis_month",
}
DATETIME_COLUMNS = {
    "approved_at",
    "shipped_at",
    "delivered_at",
    "review_created_at",
    "started_at",
    "finished_at",
    "ended_at",
    "run_at",
    "detected_at",
}
BOOLEAN_COLUMNS = {"quarantined_flag", "is_late", "is_cancelled", "is_canceled"}


def localize_value(value: object) -> object:
    """Traduz valor categórico conhecido sem modificar o valor canônico."""

    if pd.isna(value):
        return value
    return VALUE_LABELS.get(str(value).strip().casefold(), value)


def _format_boolean(value: object, *, quarantined: bool = False) -> str:
    if quarantined:
        return "Em quarentena" if bool(value) else "Não está em quarentena"
    return "Sim" if bool(value) else "Não"


def localize_dataframe(frame: pd.DataFrame) -> pd.DataFrame:
    """Prepara uma cópia legível para exibição, sem alterar o download físico."""

    visible = frame.drop(
        columns=[column for column in frame.columns if str(column).endswith("_key")],
        errors="ignore",
    ).copy()
    for column in visible.columns:
        name = str(column)
        if name in MONEY_COLUMNS:
            visible[column] = visible[column].map(format_brl)
        elif name in PERCENT_FRACTION_COLUMNS:
            visible[column] = visible[column].map(format_percent)
        elif name in PERCENT_SCALED_COLUMNS:
            visible[column] = visible[column].map(
                lambda value: format_percent(value, input_is_fraction=False)
            )
        elif name in INTEGER_COLUMNS:
            visible[column] = visible[column].map(format_integer)
        elif name in DECIMAL_COLUMNS:
            visible[column] = visible[column].map(lambda value: format_number(value, decimals=2))
        elif name in DATE_COLUMNS:
            visible[column] = visible[column].map(format_date)
        elif name in DATETIME_COLUMNS:
            visible[column] = visible[column].map(format_datetime)
        elif name == "duration_seconds":
            visible[column] = visible[column].map(format_duration)
        elif name in BOOLEAN_COLUMNS:
            visible[column] = visible[column].map(
                lambda value, quarantined=name == "quarantined_flag": _format_boolean(
                    value, quarantined=quarantined
                )
            )
        elif pd.api.types.is_object_dtype(visible[column]) or isinstance(
            visible[column].dtype, pd.StringDtype
        ):
            visible[column] = visible[column].map(localize_value)
    return visible.rename(columns=lambda column: COLUMN_LABELS.get(str(column), str(column)))


def format_brl(value: Any, *, decimals: int = 2) -> str | pd.Series:
    """Formata valor monetário sem depender da locale do sistema."""

    if isinstance(value, pd.Series):
        return value.map(lambda item: format_brl(item, decimals=decimals))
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


def format_integer(value: float | int | None) -> str:
    """Formata contagem sem casas decimais."""

    return format_number(value, decimals=0)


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


def format_datetime_seconds(value: date | datetime | pd.Timestamp | str | None) -> str:
    """Formata data e hora com segundos para tooltips técnicos."""

    if value is None or pd.isna(value):
        return "—"
    parsed = pd.to_datetime(value, errors="coerce")
    if pd.isna(parsed):
        return "—"
    return parsed.strftime("%d/%m/%Y %H:%M:%S")


def format_duration(seconds: float | int | None) -> str:
    """Produz duração compacta e legível."""

    if seconds is None or pd.isna(seconds):
        return "—"
    numeric = max(0.0, float(seconds))
    if numeric < 60:
        decimals = 1 if not numeric.is_integer() else 0
        return f"{format_number(numeric, decimals=decimals)} s"
    total_seconds = round(numeric)
    minutes, remaining_seconds = divmod(total_seconds, 60)
    hours, remaining_minutes = divmod(minutes, 60)
    if hours:
        parts = [f"{hours} h"]
        if remaining_minutes:
            parts.append(f"{remaining_minutes} min")
        if remaining_seconds:
            parts.append(f"{remaining_seconds} s")
        return " ".join(parts)
    if minutes:
        return f"{minutes} min {remaining_seconds} s"
    return f"{remaining_seconds} s"


def prepare_download_dataframe(
    frame: pd.DataFrame,
    *,
    exclude_columns: tuple[str, ...] = (),
) -> pd.DataFrame:
    """Prepara dados portáteis sem localizar medidas nem alterar o frame original."""

    prepared = frame.drop(
        columns=[column for column in exclude_columns if column in frame],
        errors="ignore",
    ).copy()
    for column in prepared.select_dtypes(include=["datetime", "datetimetz"]).columns:
        values = pd.to_datetime(prepared[column], errors="coerce")
        has_time = any(
            (value.hour, value.minute, value.second, value.microsecond) != (0, 0, 0, 0)
            for value in values.dropna()
        )
        prepared[column] = values.map(
            lambda value, include_time=has_time: (
                value.isoformat(sep=" ", timespec="seconds")
                if include_time and pd.notna(value)
                else value.strftime("%Y-%m-%d")
                if pd.notna(value)
                else None
            )
        )
    return prepared


def dataframe_to_csv(
    frame: pd.DataFrame,
    *,
    exclude_columns: tuple[str, ...] = (),
) -> bytes:
    """Exporta CSV UTF-8-SIG com ponto e vírgula e datas ISO não ambíguas."""

    prepared = prepare_download_dataframe(frame, exclude_columns=exclude_columns)
    return prepared.to_csv(index=False, sep=";").encode("utf-8-sig")

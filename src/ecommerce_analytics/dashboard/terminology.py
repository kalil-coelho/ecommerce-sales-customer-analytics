"""Contrato central de nomes de negócio e universos analíticos."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class MetricContract:
    label: str
    formula: str
    numerator: str
    denominator: str | None
    universe: str
    grain: str


METRIC_CONTRACTS: dict[str, MetricContract] = {
    "valid_orders": MetricContract(
        "Pedidos comerciais válidos",
        "COUNT(DISTINCT order_id) WHERE NOT is_canceled",
        "Pedidos não cancelados",
        None,
        "Pedidos criados no período, excluindo cancelados",
        "pedido",
    ),
    "active_customers": MetricContract(
        "Clientes com pedidos válidos",
        "COUNT(DISTINCT customer_id)",
        "Clientes distintos",
        None,
        "Clientes com ao menos um pedido comercial válido",
        "cliente",
    ),
    "repeat_customer_rate": MetricContract(
        "Taxa de clientes com recompra",
        "clientes com 2+ pedidos válidos / clientes com pedidos válidos",
        "Clientes com dois ou mais pedidos válidos",
        "Clientes com pedidos válidos",
        "Clientes da fotografia histórica filtrada",
        "cliente",
    ),
    "distinct_products_sold": MetricContract(
        "Produtos distintos vendidos",
        "COUNT(DISTINCT product_id)",
        "Produtos distintos presentes em itens válidos",
        None,
        "Itens de pedidos comerciais válidos",
        "produto",
    ),
    "units_sold": MetricContract(
        "Unidades vendidas",
        "SUM(quantity)",
        "Unidades dos itens válidos",
        None,
        "Itens de pedidos comerciais válidos",
        "item de pedido",
    ),
    "on_time_delivery_rate": MetricContract(
        "Taxa de entregas no prazo",
        "pedidos entregues no prazo / pedidos entregues",
        "Pedidos entregues até a data estimada",
        "Pedidos entregues",
        "Pedidos com entrega realizada e SLA calculável",
        "pedido entregue",
    ),
    "late_delivery_rate": MetricContract(
        "Taxa de entregas atrasadas",
        "pedidos entregues com atraso / pedidos entregues",
        "Pedidos entregues após a data estimada",
        "Pedidos entregues",
        "Pedidos com entrega realizada e SLA calculável",
        "pedido entregue",
    ),
    "cancellation_rate": MetricContract(
        "Taxa de cancelamento",
        "pedidos cancelados / pedidos criados",
        "Pedidos cancelados",
        "Todos os pedidos criados",
        "Pedidos criados no período",
        "pedido",
    ),
    "completed_return_order_rate": MetricContract(
        "Taxa de pedidos com devolução concluída",
        "pedidos com devolução concluída / pedidos comerciais válidos",
        "Pedidos distintos com ao menos uma devolução concluída",
        "Pedidos comerciais válidos",
        "Pedidos comerciais válidos no período",
        "pedido",
    ),
    "negative_review_rate": MetricContract(
        "Avaliações negativas",
        "avaliações válidas com nota 1-2 / avaliações válidas",
        "Reviews válidas com review_score entre 1 e 2",
        "Reviews com review_score preenchido e válido",
        "Uma linha por review_id válido",
        "avaliação",
    ),
    "recognized_margin_rate": MetricContract(
        "Margem reconhecida %",
        "lucro reconhecido / receita reconhecida",
        "Lucro reconhecido",
        "Receita reconhecida",
        "Pedidos comerciais válidos",
        "pedido",
    ),
    "quality_rule_approval_rate": MetricContract(
        "Taxa de regras aprovadas",
        "regras aprovadas / regras executadas",
        "Regras com status passed",
        "Regras executadas",
        "Execução de qualidade selecionada",
        "regra por execução",
    ),
    "pipeline_raw_rows": MetricContract(
        "Linhas Raw processadas",
        "rows_processed da execução",
        "Linhas físicas de entrada Raw",
        None,
        "Execução do pipeline",
        "execução",
    ),
}


def metric_title(name: str) -> str:
    """Retorna o nome canônico de uma métrica conhecida."""

    return METRIC_CONTRACTS[name].label

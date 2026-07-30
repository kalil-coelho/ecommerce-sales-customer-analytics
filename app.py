"""Dashboard Streamlit do projeto de analytics de e-commerce."""

from __future__ import annotations

import logging
import sys
from datetime import date
from pathlib import Path

import pandas as pd
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent
SOURCE_ROOT = PROJECT_ROOT / "src"
if str(SOURCE_ROOT) not in sys.path:
    sys.path.insert(0, str(SOURCE_ROOT))

from ecommerce_analytics.dashboard.components import DashboardContext  # noqa: E402
from ecommerce_analytics.dashboard.constants import (  # noqa: E402
    EXPECTED_RELATIONS,
    OPTIONAL_RELATIONS,
    PAGE_RELATIONS,
)
from ecommerce_analytics.dashboard.data import (  # noqa: E402
    DashboardDataError,
    database_fingerprint,
    discover_relations,
    read_relation,
)
from ecommerce_analytics.dashboard.filter_notice import (  # noqa: E402
    executive_filter_notice_details,
    materially_selected_filters,
    relevant_filter_limitations,
)
from ecommerce_analytics.dashboard.filtering import (  # noqa: E402
    FILTER_LABELS,
    build_seller_identity,
    collect_filter_options,
    filter_frames,
    period_bounds,
    previous_period_filters,
    unapplied_filters_by_relation,
)
from ecommerce_analytics.dashboard.formatting import (  # noqa: E402
    format_date,
    localize_value,
)
from ecommerce_analytics.dashboard.models import (  # noqa: E402
    GlobalFilters,
    SellerIdentity,
)
from ecommerce_analytics.dashboard.pages import PAGE_RENDERERS  # noqa: E402

LOGGER = logging.getLogger("ecommerce_analytics.dashboard")
DATABASE_PATH = PROJECT_ROOT / "database" / "ecommerce_analytics.duckdb"

st.set_page_config(
    page_title="E-commerce Analytics",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
    menu_items={
        "About": (
            "Projeto público de portfólio com dados integralmente sintéticos. "
            "Métricas lidas das camadas Gold no DuckDB."
        )
    },
)


@st.cache_data(show_spinner=False, ttl=900)
def _cached_relations(
    database_path: str,
    fingerprint: tuple[int, int],
) -> tuple[str, ...]:
    """Descobre relações; a assinatura participa da chave do cache."""

    _ = fingerprint
    return discover_relations(Path(database_path))


@st.cache_data(show_spinner=False, ttl=900)
def _cached_relation(
    database_path: str,
    relation: str,
    fingerprint: tuple[int, int],
) -> pd.DataFrame:
    """Carrega uma view em conexão efêmera somente leitura."""

    _ = fingerprint
    return read_relation(Path(database_path), relation)


def _load_frames(
    available: tuple[str, ...],
    fingerprint: tuple[int, int],
) -> tuple[dict[str, pd.DataFrame], dict[str, str]]:
    frames: dict[str, pd.DataFrame] = {}
    failures: dict[str, str] = {}
    with st.spinner("Lendo as camadas Gold do DuckDB…"):
        for relation in EXPECTED_RELATIONS + OPTIONAL_RELATIONS:
            if relation not in available:
                continue
            try:
                frames[relation] = _cached_relation(
                    str(DATABASE_PATH),
                    relation,
                    fingerprint,
                )
            except DashboardDataError as exc:
                failures[relation] = str(exc)
    return frames, failures


def _filter_sources(frames: dict[str, pd.DataFrame]) -> list[pd.DataFrame]:
    technical_relations = {
        "vw_data_quality_summary",
        "fact_data_quality",
        "quarantine",
        "vw_pipeline_history",
        "gold_pipeline_stages",
        "gold_operational_funnel",
        "vw_operational_funnel",
    }
    return [
        frame
        for relation, frame in frames.items()
        if relation not in technical_relations and not frame.empty
    ]


def _multiselect(
    label: str,
    options: tuple[str, ...],
    *,
    key: str,
    help_text: str | None = None,
) -> tuple[str, ...]:
    if not options:
        st.sidebar.multiselect(
            label,
            options=[],
            disabled=True,
            key=f"{key}_unavailable",
            help="A dimensão não está presente nas views disponíveis.",
        )
        return ()
    values = st.sidebar.multiselect(
        label,
        options=options,
        default=[],
        placeholder="Todos",
        key=key,
        help=help_text,
        format_func=lambda value: str(localize_value(value)),
    )
    return tuple(str(value) for value in values)


def _date_filter(
    minimum: date | None,
    maximum: date | None,
) -> tuple[date | None, date | None]:
    if minimum is None or maximum is None:
        st.sidebar.date_input(
            "Período",
            value=None,
            disabled=True,
            help="Nenhuma dimensão temporal foi encontrada.",
        )
        return None, None
    selection = st.sidebar.date_input(
        "Período",
        value=(minimum, maximum),
        min_value=minimum,
        max_value=maximum,
        format="DD/MM/YYYY",
        key="filter_period",
        help="Usa a data de compra nas páginas comerciais; fontes incompatíveis são declaradas.",
    )
    if isinstance(selection, (tuple, list)):
        if len(selection) == 2:
            return selection[0], selection[1]
        if len(selection) == 1:
            return selection[0], selection[0]
    if isinstance(selection, date):
        return selection, selection
    return minimum, maximum


def _render_sidebar(
    frames: dict[str, pd.DataFrame],
    fingerprint: tuple[int, int],
) -> tuple[str, GlobalFilters, SellerIdentity]:
    st.sidebar.title("E-commerce Analytics")
    st.sidebar.caption("Painel executivo e operacional")
    navigation_groups = {
        "Executivo": [("Resumo executivo", "Resumo", "🏠", "resumo")],
        "Comercial": [
            ("Vendas", "Vendas", "📈", "vendas"),
            ("Produtos e categorias", "Produtos", "📦", "produtos"),
            ("Regiões e canais", "Regiões", "🗺️", "regioes"),
        ],
        "Clientes": [
            ("Clientes", "Clientes", "👥", "clientes"),
            ("Coortes e retenção", "Coortes", "🔁", "coortes"),
            ("Experiência do cliente", "Experiência", "⭐", "experiencia"),
        ],
        "Operações": [
            ("Operações e entregas", "Operações", "🚚", "operacoes"),
            ("Qualidade dos dados", "Qualidade", "✅", "qualidade"),
            ("Pipeline", "Pipeline", "⚙️", "pipeline"),
        ],
    }
    title_to_page: dict[str, str] = {}
    page_groups: dict[str, list[st.Page]] = {}
    for group, definitions in navigation_groups.items():
        page_groups[group] = []
        for internal, title, icon, url_path in definitions:
            title_to_page[title] = internal
            page_groups[group].append(
                st.Page(lambda: None, title=title, icon=icon, url_path=url_path)
            )
    selected = st.navigation(page_groups, position="sidebar", expanded=True)
    page = title_to_page[selected.title]
    selected.run()

    st.sidebar.divider()
    st.sidebar.markdown("#### Filtros globais")
    source_frames = _filter_sources(frames)
    seller_identity = build_seller_identity(source_frames)
    options = collect_filter_options(
        source_frames,
        seller_identity=seller_identity,
    )
    minimum, maximum = period_bounds(source_frames)
    start_date, end_date = _date_filter(minimum, maximum)
    states = _multiselect("Estado (UF)", options["state"], key="filter_state")
    regions = _multiselect("Região", options["region"], key="filter_region")
    categories = _multiselect(
        "Categoria",
        options["category"],
        key="filter_category",
    )
    subcategories = _multiselect(
        "Subcategoria",
        options["subcategory"],
        key="filter_subcategory",
    )
    seller_labels = _multiselect(
        "Vendedor",
        options["seller"],
        key="filter_seller",
    )
    sellers = seller_identity.canonical_tokens(seller_labels)
    statuses = _multiselect(
        "Status do pedido",
        options["status"],
        key="filter_status",
    )
    rfm_segments = _multiselect(
        "Segmento RFM",
        options["rfm_segment"],
        key="filter_rfm",
    )
    payment_types = _multiselect(
        "Tipo de pagamento",
        options["payment_type"],
        key="filter_payment",
    )
    sales_channels = _multiselect(
        "Canal de venda",
        options["sales_channel"],
        key="filter_sales_channel",
    )

    filters = GlobalFilters(
        start_date=start_date,
        end_date=end_date,
        states=states,
        regions=regions,
        categories=categories,
        subcategories=subcategories,
        sellers=sellers,
        statuses=statuses,
        rfm_segments=rfm_segments,
        payment_types=payment_types,
        sales_channels=sales_channels,
    )

    st.sidebar.divider()
    if st.sidebar.button(
        "Limpar filtros",
        width="stretch",
        icon=":material/filter_alt_off:",
    ):
        for key in tuple(st.session_state):
            if key.startswith("filter_"):
                del st.session_state[key]
        st.rerun()
    if st.sidebar.button(
        "Atualizar dados",
        width="stretch",
        icon=":material/refresh:",
        help="Limpa o cache e relê o arquivo DuckDB.",
    ):
        st.cache_data.clear()
        st.rerun()
    updated_at = pd.Timestamp(fingerprint[0], unit="ns")
    st.sidebar.caption(f"Banco atualizado em {format_date(updated_at)} · leitura somente leitura")
    st.sidebar.caption(
        "A compatibilidade é validada por fonte. Seleções não aplicáveis são "
        "identificadas explicitamente na página."
    )
    return page, filters, seller_identity


def _apply_style() -> None:
    """Tema definido oficialmente em ``.streamlit/config.toml``."""

    return
    st.markdown(
        """
        <style>
        :root {
          --brand: #1877c9;
          --ink: #203040;
          --muted: #6b7c8f;
          --line: #e6edf3;
        }
        [data-testid="stAppViewContainer"] {
          background:
            radial-gradient(circle at 96% 0%, rgba(24,119,201,.07), transparent 22rem),
            #f7f9fc;
        }
        [data-testid="stHeader"] { background: rgba(247,249,252,.86); }
        [data-testid="stSidebar"] { border-right: 1px solid var(--line); }
        .block-container {
          max-width: 1500px;
          padding-top: 2.1rem;
          padding-bottom: 3rem;
        }
        h1, h2, h3 { color: var(--ink); letter-spacing: -.025em; }
        h1 { font-size: 2.1rem !important; }
        [data-testid="stMetric"] {
          background: rgba(255,255,255,.92);
          border: 1px solid var(--line);
          border-radius: 14px;
          padding: .9rem 1rem;
          box-shadow: 0 6px 20px rgba(30,55,80,.04);
        }
        [data-testid="stMetricLabel"] { color: var(--muted); }
        [data-testid="stPlotlyChart"] {
          background: #fff;
          border: 1px solid var(--line);
          border-radius: 14px;
          box-shadow: 0 6px 20px rgba(30,55,80,.035);
          overflow: hidden;
        }
        .brand {
          display: flex;
          align-items: center;
          gap: .72rem;
          margin: .2rem 0 1.25rem;
        }
        .brand-mark {
          display: grid;
          place-items: center;
          width: 2.3rem;
          height: 2.3rem;
          border-radius: .7rem;
          background: linear-gradient(145deg, #1877c9, #12a594);
          color: white;
          font-weight: 800;
        }
        .brand-title { color: var(--ink); font-weight: 750; line-height: 1.1; }
        .brand-subtitle {
          color: var(--muted);
          font-size: .74rem;
          text-transform: uppercase;
          letter-spacing: .1em;
        }
        .synthetic-note {
          display: flex;
          align-items: center;
          gap: .55rem;
          border: 1px solid #cfe3f5;
          background: #eef7ff;
          color: #194c73;
          padding: .62rem .82rem;
          border-radius: .72rem;
          margin-bottom: 1rem;
          font-size: .91rem;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def main() -> None:
    """Inicializa o dashboard e despacha a página selecionada."""

    _apply_style()
    try:
        fingerprint = database_fingerprint(DATABASE_PATH)
        discovered = _cached_relations(str(DATABASE_PATH), fingerprint)
    except DashboardDataError as exc:
        st.error(str(exc), icon="⚠️")
        st.code("python -m ecommerce_analytics.cli run-all", language="powershell")
        st.stop()

    dashboard_relations = EXPECTED_RELATIONS + OPTIONAL_RELATIONS
    available = tuple(relation for relation in dashboard_relations if relation in discovered)
    if not available:
        st.error(
            "O banco existe, mas nenhuma view esperada foi encontrada. "
            "Execute a modelagem SQL e a carga Gold.",
            icon="⚠️",
        )
        st.stop()

    frames, failures = _load_frames(available, fingerprint)
    page, filters, seller_identity = _render_sidebar(frames, fingerprint)
    filtered = filter_frames(
        frames,
        filters,
        seller_identity=seller_identity,
    )
    previous_filtered = filter_frames(
        frames,
        previous_period_filters(filters),
        seller_identity=seller_identity,
    )
    incompatible = unapplied_filters_by_relation(filtered, PAGE_RELATIONS[page])
    if page == "Resumo executivo":
        default_start, default_end = period_bounds(_filter_sources(frames))
        active_filters = materially_selected_filters(
            filters,
            default_start=default_start,
            default_end=default_end,
        )
        relevant_limitations = relevant_filter_limitations(incompatible, active_filters)
        if relevant_limitations:
            st.warning(
                "Alguns filtros não se aplicam a todos os indicadores desta página.",
                icon="⚠️",
            )
            with st.expander("Detalhes dos filtros", expanded=False):
                for detail in executive_filter_notice_details(relevant_limitations):
                    st.caption(detail)
                st.caption(
                    "Os demais indicadores permanecem no universo compatível documentado."
                )
    elif incompatible:
        details = "; ".join(
            f"{relation}: {', '.join(FILTER_LABELS.get(name, name) for name in names)}"
            for relation, names in sorted(incompatible.items())
        )
        st.warning(
            "Filtros selecionados não são aplicáveis a todas as fontes desta página. "
            "Os componentes dessas fontes permanecem no universo próprio e estão "
            f"declarados aqui — {details}.",
            icon="⚠️",
        )

    expected_for_page = PAGE_RELATIONS[page]
    missing = [
        relation for relation in expected_for_page if relation not in frames or relation in failures
    ]
    if missing:
        with st.expander(
            f"Fontes parciais nesta página ({len(missing)} indisponíveis)",
            expanded=False,
        ):
            st.write(", ".join(f"`{relation}`" for relation in missing))
            st.caption(
                "Os componentes com fonte disponível continuam ativos; os demais "
                "exibem um estado vazio explícito."
            )
    if failures:
        LOGGER.warning(
            "Falha controlada ao carregar %d relação(ões) do dashboard.",
            len(failures),
        )

    context = DashboardContext(
        frames=filtered,
        available_relations=available,
        previous_frames=previous_filtered,
        filters=filters,
        updated_at=pd.Timestamp(fingerprint[0], unit="ns"),
    )
    st.session_state["_dashboard_context"] = context
    try:
        PAGE_RENDERERS[page](context)
    except Exception as exc:
        LOGGER.error(
            "Falha controlada ao renderizar a página %s (%s).",
            page,
            type(exc).__name__,
        )
        st.error(
            "A página não pôde ser montada porque uma view possui schema incompatível. "
            "Reexecute a modelagem e confira o contrato SQL esperado.",
            icon="⚠️",
        )
        st.caption(f"Detalhe técnico resumido: {type(exc).__name__}")

    st.divider()
    st.caption(
        "Fonte: DuckDB local · views Gold · dados sintéticos determinísticos · "
        "métricas filtradas por dimensões compatíveis; incompatibilidades são declaradas."
    )


if __name__ == "__main__":
    main()

from __future__ import annotations

import pytest

from ecommerce_analytics.dashboard.components import DashboardContext
from ecommerce_analytics.dashboard.pages import PAGE_RENDERERS


@pytest.mark.parametrize(("page_name", "renderer"), PAGE_RENDERERS.items())
def test_every_page_handles_a_fully_filtered_empty_state(
    page_name: str,
    renderer: object,
) -> None:
    context = DashboardContext(frames={}, available_relations=())

    assert page_name
    renderer(context)  # type: ignore[operator]

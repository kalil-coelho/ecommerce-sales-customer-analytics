from __future__ import annotations

import tomllib
from pathlib import Path


def test_heading_font_weights_follow_streamlit_contract() -> None:
    project_root = Path(__file__).resolve().parents[2]
    config = tomllib.loads(
        (project_root / ".streamlit" / "config.toml").read_text(encoding="utf-8")
    )
    weights = config["theme"]["headingFontWeights"]

    assert len(weights) == 6
    assert all(100 <= weight <= 900 and weight % 100 == 0 for weight in weights)


def test_chart_color_scales_are_documented_seven_stop_palettes() -> None:
    project_root = Path(__file__).resolve().parents[2]
    theme = tomllib.loads(
        (project_root / ".streamlit" / "config.toml").read_text(encoding="utf-8")
    )["theme"]

    assert len(theme["chartSequentialColors"]) == 7
    assert len(theme["chartDivergingColors"]) == 7
    assert all(
        color.startswith("#") and len(color) == 7 for color in theme["chartSequentialColors"]
    )
    assert all(color.startswith("#") and len(color) == 7 for color in theme["chartDivergingColors"])

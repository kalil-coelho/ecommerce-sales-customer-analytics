#!/usr/bin/env sh
set -eu
python -m ecommerce_analytics.cli run-all
streamlit run app.py

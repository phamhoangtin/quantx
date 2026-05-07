from __future__ import annotations

from typing import Any

import streamlit as st


def render_signal_card(row: dict[str, Any]) -> None:
    ticker = row.get("ticker", "-")
    market = row.get("market", "-")
    name = row.get("name") or "Unnamed"
    composite = _fmt_number(row.get("composite_score"))
    swing = _fmt_number(row.get("swing_score"))
    position = _fmt_number(row.get("position_score"))
    recommendation = row.get("recommendation", "-")
    explanation = row.get("llm_explanation") or "Rule-based signal ready. LLM explanation chưa có."

    st.markdown(
        f"""
        <div class="qx-signal-card">
            <div class="qx-signal-card-top">
                <div>
                    <div class="qx-signal-ticker">{ticker}</div>
                    <div class="qx-signal-name">{name}</div>
                </div>
                <div class="qx-signal-badge qx-badge-{recommendation.lower()}">{recommendation}</div>
            </div>
            <div class="qx-signal-market">{market}</div>
            <div class="qx-signal-score-row">
                <div>
                    <span class="qx-signal-label">Composite</span>
                    <div class="qx-signal-score">{composite}</div>
                </div>
                <div>
                    <span class="qx-signal-label">Swing</span>
                    <div class="qx-signal-subscore">{swing}</div>
                </div>
                <div>
                    <span class="qx-signal-label">Position</span>
                    <div class="qx-signal-subscore">{position}</div>
                </div>
            </div>
            <div class="qx-signal-note">{explanation}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _fmt_number(value: Any) -> str:
    if value is None:
        return "-"
    try:
        return f"{float(value):.2f}"
    except (TypeError, ValueError):
        return str(value)

from __future__ import annotations

from datetime import date

import pandas as pd
import streamlit as st

from app.scoring.screener import ScreenResult, screen
from app.storage.database import db_session
from app.ui.components.signal_card import render_signal_card


DEFAULT_MARKET = "VN"


def render_page() -> None:
    _inject_page_css()
    _render_shell_header()

    with st.sidebar:
        st.markdown('<div class="qx-side-brand">Intelligence</div>', unsafe_allow_html=True)
        selected_market = st.selectbox(
            "Market Origin",
            options=["ALL", "VN", "US", "HK", "SG", "JP"],
            index=1,
        )
        top_n = st.slider("Top signals mỗi nhóm", min_value=5, max_value=30, value=10, step=5)
        min_avg_volume = st.number_input(
            "Min avg volume (20D)",
            min_value=0,
            value=0,
            step=10000,
        )
        max_rs_rank = st.number_input(
            "Max RS rank",
            min_value=0,
            value=0,
            step=10,
            help="0 = tắt filter",
        )
        target_date = st.text_input(
            "Signal date",
            value="latest",
            help="Nhập YYYY-MM-DD hoặc để latest",
        )

    market = None if selected_market == "ALL" else selected_market
    requested_date = _parse_signal_date(target_date)
    volume_filter = min_avg_volume or None
    rs_filter = max_rs_rank or None

    with db_session() as conn:
        result = screen(
            conn=conn,
            market=market,
            signal_date=requested_date,
            min_avg_volume=volume_filter,
            max_rs_rank=rs_filter,
            top_n=top_n,
        )

    _render_hero(result)

    if not result.has_results:
        st.markdown(
            """
            <div class="qx-empty">
                <div class="qx-empty-title">No signals found</div>
                <div class="qx-empty-copy">
                    Chưa có dữ liệu phù hợp với bộ filter hiện tại. Hãy chạy `run_scoring.py`
                    hoặc nới filter trong sidebar.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        return

    _render_strategy_tabs()
    _render_highlights(result)
    _render_signal_table(result)


def _render_shell_header() -> None:
    st.markdown(
        """
        <div class="qx-topbar">
            <div>
                <div class="qx-kicker">Obsidian Finance</div>
                <h1 class="qx-page-title">Signals Scanner</h1>
                <p class="qx-page-copy">
                    Advanced rule-based market scan for swing entries and position setups across tracked markets.
                </p>
            </div>
            <div class="qx-topbar-badges">
                <div class="qx-topbar-badge">
                    <span class="qx-topbar-label">Mode</span>
                    <span class="qx-topbar-value">Deterministic</span>
                </div>
                <div class="qx-topbar-badge">
                    <span class="qx-topbar-label">Engine</span>
                    <span class="qx-topbar-value">QuantX Core</span>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_hero(result: ScreenResult) -> None:
    signal_date = result.signal_date.strftime("%Y-%m-%d")
    buy_count = len(result.buy_signals)
    watch_count = len(result.watch_signals)
    active_market = result.market or "GLOBAL"
    signal_count = buy_count + watch_count

    metrics = st.columns(4)
    _metric_card(metrics[0], "Signal Date", signal_date, "Snapshot ready")
    _metric_card(metrics[1], "Market", active_market, "Filtered universe")
    _metric_card(metrics[2], "Actionable", str(signal_count), "BUY + WATCH")
    _metric_card(metrics[3], "Universe", str(result.total_screened), "Rows screened")


def _render_strategy_tabs() -> None:
    st.markdown(
        """
        <div class="qx-strategy-tabs">
            <div class="qx-strategy-tab qx-active">Long-term Compounders</div>
            <div class="qx-strategy-tab">Pullback in Uptrend</div>
            <div class="qx-strategy-tab">Breakout Candidates</div>
            <div class="qx-strategy-tab">Oversold Reversal</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_highlights(result: ScreenResult) -> None:
    st.markdown('<div class="qx-section-title">Top Highlights</div>', unsafe_allow_html=True)
    cards = st.columns(3)
    top_rows = result.top_signals.head(3).to_dict("records")

    for column, row in zip(cards, top_rows, strict=False):
        with column:
            render_signal_card(row)

    for column in cards[len(top_rows):]:
        with column:
            st.markdown(
                """
                <div class="qx-signal-card qx-signal-card-empty">
                    <div class="qx-signal-name">Waiting for more qualifying signals</div>
                </div>
                """,
                unsafe_allow_html=True,
            )


def _render_signal_table(result: ScreenResult) -> None:
    st.markdown('<div class="qx-section-title">Scanner Table</div>', unsafe_allow_html=True)

    display_df = result.top_signals.copy()
    display_df["signal_type"] = display_df["recommendation"].map(
        {"BUY": "Long-term Compounders", "WATCH": "Watchlist Setup"}
    ).fillna("Monitor")
    display_df["name"] = display_df["name"].fillna("-")
    display_df["sector"] = display_df["sector"].fillna("-")
    display_df["composite_score"] = display_df["composite_score"].map(lambda v: round(float(v), 2))
    display_df["swing_score"] = display_df["swing_score"].map(lambda v: round(float(v), 2))
    display_df["position_score"] = display_df["position_score"].map(lambda v: round(float(v), 2))

    st.dataframe(
        display_df[
            [
                "ticker",
                "name",
                "market",
                "sector",
                "recommendation",
                "composite_score",
                "swing_score",
                "position_score",
                "signal_type",
            ]
        ],
        use_container_width=True,
        hide_index=True,
    )

    with st.expander("BUY signals", expanded=True):
        st.dataframe(result.buy_signals, use_container_width=True, hide_index=True)

    with st.expander("WATCH signals", expanded=False):
        st.dataframe(result.watch_signals, use_container_width=True, hide_index=True)


def _metric_card(column: st.delta_generator.DeltaGenerator, label: str, value: str, note: str) -> None:
    with column:
        st.markdown(
            f"""
            <div class="qx-metric-card">
                <div class="qx-metric-label">{label}</div>
                <div class="qx-metric-value">{value}</div>
                <div class="qx-metric-note">{note}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def _parse_signal_date(raw_value: str) -> date | None:
    value = raw_value.strip().lower()
    if not value or value == "latest":
        return None
    try:
        return date.fromisoformat(raw_value.strip())
    except ValueError:
        st.warning("`Signal date` không hợp lệ. Đang fallback sang latest.")
        return None


def _inject_page_css() -> None:
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Manrope:wght@600;700;800&family=Inter:wght@400;500;600&display=swap');

        :root {
            --qx-bg: #0b0e11;
            --qx-surface: #111417;
            --qx-panel: rgba(29, 32, 35, 0.72);
            --qx-panel-2: #191c1f;
            --qx-border: rgba(140, 144, 159, 0.14);
            --qx-text: #e1e2e7;
            --qx-muted: #9ca3b3;
            --qx-primary: #adc6ff;
            --qx-primary-deep: #4d8eff;
            --qx-green: #44e092;
            --qx-red: #ffb4aa;
        }

        .stApp {
            background:
                radial-gradient(circle at top right, rgba(77, 142, 255, 0.18), transparent 28%),
                radial-gradient(circle at top left, rgba(68, 224, 146, 0.08), transparent 18%),
                linear-gradient(180deg, #0b0e11 0%, #111417 100%);
            color: var(--qx-text);
            font-family: 'Inter', sans-serif;
        }

        .block-container {
            padding-top: 2rem;
            padding-bottom: 3rem;
            max-width: 1320px;
        }

        [data-testid="stSidebar"] {
            background: rgba(11, 14, 17, 0.92);
            border-right: 1px solid var(--qx-border);
        }

        [data-testid="stSidebar"] * {
            color: var(--qx-text);
        }

        .qx-side-brand {
            font-family: 'Manrope', sans-serif;
            font-size: 1.3rem;
            font-weight: 800;
            letter-spacing: -0.04em;
            margin-bottom: 1rem;
            color: var(--qx-primary);
        }

        .qx-topbar {
            display: flex;
            justify-content: space-between;
            gap: 1.5rem;
            align-items: flex-start;
            margin-bottom: 1.25rem;
            padding: 1.4rem 1.5rem;
            background: linear-gradient(180deg, rgba(17,20,23,0.95), rgba(17,20,23,0.72));
            border: 1px solid var(--qx-border);
            border-radius: 24px;
            box-shadow: 0 24px 80px rgba(0, 0, 0, 0.25);
            backdrop-filter: blur(18px);
        }

        .qx-kicker {
            color: var(--qx-primary);
            text-transform: uppercase;
            font-size: 0.72rem;
            letter-spacing: 0.24em;
            font-weight: 700;
            margin-bottom: 0.5rem;
        }

        .qx-page-title {
            font-family: 'Manrope', sans-serif;
            font-weight: 800;
            letter-spacing: -0.05em;
            margin: 0;
            font-size: 2.3rem;
        }

        .qx-page-copy {
            margin-top: 0.4rem;
            color: var(--qx-muted);
            max-width: 42rem;
            line-height: 1.65;
            font-size: 0.95rem;
        }

        .qx-topbar-badges {
            display: flex;
            gap: 0.75rem;
            flex-wrap: wrap;
        }

        .qx-topbar-badge, .qx-metric-card, .qx-signal-card, .qx-empty {
            background: var(--qx-panel);
            border: 1px solid var(--qx-border);
            border-radius: 22px;
            backdrop-filter: blur(18px);
        }

        .qx-topbar-badge {
            min-width: 128px;
            padding: 0.9rem 1rem;
        }

        .qx-topbar-label, .qx-metric-label, .qx-signal-label {
            display: block;
            color: var(--qx-muted);
            text-transform: uppercase;
            letter-spacing: 0.16em;
            font-size: 0.67rem;
            font-weight: 700;
        }

        .qx-topbar-value {
            display: block;
            margin-top: 0.35rem;
            font-family: 'Manrope', sans-serif;
            font-size: 1rem;
            font-weight: 800;
        }

        .qx-metric-card {
            padding: 1rem 1.1rem;
            min-height: 140px;
        }

        .qx-metric-value {
            margin-top: 0.7rem;
            font-family: 'Manrope', sans-serif;
            font-size: 1.85rem;
            font-weight: 800;
            letter-spacing: -0.05em;
            color: #f4f7ff;
        }

        .qx-metric-note {
            margin-top: 0.55rem;
            color: var(--qx-muted);
            font-size: 0.85rem;
        }

        .qx-section-title {
            margin: 1.6rem 0 0.9rem;
            font-family: 'Manrope', sans-serif;
            font-weight: 800;
            font-size: 1.1rem;
            letter-spacing: -0.03em;
        }

        .qx-strategy-tabs {
            display: flex;
            flex-wrap: wrap;
            gap: 0.75rem;
            margin: 1.3rem 0 1.6rem;
        }

        .qx-strategy-tab {
            padding: 0.7rem 1rem;
            border-radius: 999px;
            background: rgba(25, 28, 31, 0.9);
            border: 1px solid transparent;
            color: var(--qx-muted);
            font-size: 0.88rem;
            font-weight: 600;
        }

        .qx-strategy-tab.qx-active {
            background: linear-gradient(135deg, var(--qx-primary) 0%, var(--qx-primary-deep) 100%);
            color: #09101b;
            box-shadow: 0 16px 40px rgba(77, 142, 255, 0.28);
        }

        .qx-signal-card {
            padding: 1rem 1.1rem;
            min-height: 220px;
        }

        .qx-signal-card-empty {
            display: flex;
            align-items: center;
            justify-content: center;
        }

        .qx-signal-card-top {
            display: flex;
            justify-content: space-between;
            gap: 0.75rem;
            align-items: flex-start;
        }

        .qx-signal-ticker {
            font-family: 'Manrope', sans-serif;
            font-size: 1.45rem;
            font-weight: 800;
            letter-spacing: -0.04em;
        }

        .qx-signal-name, .qx-signal-note, .qx-signal-market {
            color: var(--qx-muted);
            font-size: 0.86rem;
        }

        .qx-signal-market {
            margin-top: 0.45rem;
            text-transform: uppercase;
            letter-spacing: 0.14em;
            font-size: 0.68rem;
            font-weight: 700;
        }

        .qx-signal-badge {
            padding: 0.4rem 0.7rem;
            border-radius: 999px;
            font-size: 0.72rem;
            font-weight: 800;
            letter-spacing: 0.12em;
        }

        .qx-badge-buy {
            background: rgba(68, 224, 146, 0.14);
            color: var(--qx-green);
        }

        .qx-badge-watch {
            background: rgba(173, 198, 255, 0.12);
            color: var(--qx-primary);
        }

        .qx-badge-avoid {
            background: rgba(255, 180, 170, 0.12);
            color: var(--qx-red);
        }

        .qx-signal-score-row {
            display: grid;
            grid-template-columns: 1.1fr 1fr 1fr;
            gap: 0.75rem;
            margin: 1.1rem 0 1rem;
        }

        .qx-signal-score {
            font-family: 'Manrope', sans-serif;
            font-size: 1.75rem;
            font-weight: 800;
            letter-spacing: -0.05em;
            margin-top: 0.4rem;
        }

        .qx-signal-subscore {
            font-family: 'Manrope', sans-serif;
            font-size: 1.05rem;
            font-weight: 700;
            margin-top: 0.5rem;
        }

        .qx-empty {
            padding: 2rem;
            margin-top: 1.2rem;
            text-align: center;
        }

        .qx-empty-title {
            font-family: 'Manrope', sans-serif;
            font-size: 1.3rem;
            font-weight: 800;
        }

        .qx-empty-copy {
            margin-top: 0.6rem;
            color: var(--qx-muted);
        }

        [data-testid="stDataFrame"] {
            border: 1px solid var(--qx-border);
            border-radius: 20px;
            overflow: hidden;
            background: rgba(11, 14, 17, 0.72);
        }

        .stExpander {
            border: 1px solid var(--qx-border);
            border-radius: 20px;
            background: rgba(17, 20, 23, 0.6);
        }

        @media (max-width: 900px) {
            .qx-topbar {
                flex-direction: column;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.ui._morning_feed_loader import render_page


st.set_page_config(
    page_title="QuantX Intelligence Scanner",
    page_icon="◆",
    layout="wide",
    initial_sidebar_state="expanded",
)


def main() -> None:
    render_page()


if __name__ == "__main__":
    main()

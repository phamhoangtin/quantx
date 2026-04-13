"""
quantx project initializer.
Run once from the repo root: python init_project.py
"""

import os

BASE_DIR = "."

# ─────────────────────────────────────────────────────────────
# FOLDER TREE
# ─────────────────────────────────────────────────────────────
FOLDERS = [
    "app/api/routes",
    "app/core",
    "app/providers/vn",
    "app/providers/global_markets",
    "app/providers/news",
    "app/ingestion",
    "app/storage/repositories",
    "app/features",
    "app/scoring",
    "app/backtesting",
    "app/agents/prompt_templates",
    "app/services",
    "app/ui/pages",
    "app/ui/components",
    "data/duckdb",
    "data/raw/prices/vn",
    "data/raw/prices/global",
    "data/raw/dividends",
    "data/raw/news",
    "data/processed/features",
    "data/processed/signals",
    "data/exports",
    "notebooks",
    "scripts",
    "tests/test_providers",
    "tests/test_features",
    "tests/test_scoring",
    "tests/test_agents",
    "logs",
    "docs",
]

FILES = {}

# ── app/core/config.py ───────────────────────────────────────
FILES["app/core/config.py"] = """\
from __future__ import annotations
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".venv_quantx",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # Database
    duckdb_path: str = Field("data/duckdb/stocklens.duckdb")

    # Anthropic
    anthropic_api_key: str = Field("")
    anthropic_model: str = Field("claude-sonnet-4-20250514")

    # Telegram
    telegram_bot_token: str = Field("")
    telegram_chat_id: str = Field("")

    # moomoo OpenD gateway
    moomoo_host: str = Field("127.0.0.1")
    moomoo_port: int = Field(11111)

    # Market defaults
    vn_benchmark: str = Field("VNINDEX")
    us_benchmark: str = Field("SPY")
    vn_risk_free_rate: float = Field(0.048)   # SBV 12-month rate — update monthly
    us_risk_free_rate: float = Field(0.043)   # Fed funds rate — update monthly

    # Signal engine
    top_n_signals: int = Field(10)
    swing_weight: float = Field(0.40)
    position_weight: float = Field(0.60)

    # Feature flags
    enable_llm_explanations: bool = Field(True)
    enable_telegram: bool = Field(True)


settings = Settings()
"""

# ── app/core/constants.py ─────────────────────────────────────
FILES["app/core/constants.py"] = """\
from __future__ import annotations


class Market:
    VN = "VN"
    US = "US"
    HK = "HK"
    SG = "SG"
    JP = "JP"


ALL_MARKETS = [Market.VN, Market.US, Market.HK, Market.SG, Market.JP]

BENCHMARK = {
    Market.VN: "VNINDEX",
    Market.US: "SPY",
    Market.HK: "HSI",
    Market.SG: "STI",
    Market.JP: "NKY",
}


class Recommendation:
    BUY   = "BUY"
    WATCH = "WATCH"
    AVOID = "AVOID"


SCORE_THRESHOLDS = {
    Recommendation.BUY:   70.0,
    Recommendation.WATCH: 50.0,
}


class EventType:
    DIVIDEND = "dividend"
    EARNINGS = "earnings"
    MACRO    = "macro"
    SCANDAL  = "scandal"
    POLICY   = "policy"
    OTHER    = "other"


class Sentiment:
    POSITIVE = "positive"
    NEGATIVE = "negative"
    NEUTRAL  = "neutral"


class Strategy:
    SWING    = "swing"     # 1-4 weeks
    POSITION = "position"  # 1-3 months


# History
HISTORY_YEARS = 10

# Indicator params
RSI_PERIOD       = 14
MACD_FAST        = 12
MACD_SLOW        = 26
MACD_SIGNAL      = 9
BB_PERIOD        = 20
BB_STD           = 2.0
ATR_PERIOD       = 14
ADX_PERIOD       = 14
EMA_SHORT        = 20
EMA_MID          = 50
EMA_LONG         = 200
RS_LOOKBACK_DAYS = 126   # ~6 months
STOCH_K          = 14
STOCH_D          = 3
"""

# ── app/core/logging.py ───────────────────────────────────────
FILES["app/core/logging.py"] = """\
from __future__ import annotations
from loguru import logger
import sys

logger.remove()
logger.add(
    sys.stdout,
    format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level:<8}</level> | <cyan>{name}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
    level="INFO",
    colorize=True,
)
logger.add(
    "logs/stocklens.log",
    rotation="1 week",
    retention="1 month",
    level="DEBUG",
    encoding="utf-8",
)

__all__ = ["logger"]
"""

# ── app/core/exceptions.py ────────────────────────────────────
FILES["app/core/exceptions.py"] = """\
from __future__ import annotations


class StockLensError(Exception):
    \"\"\"Base exception\"\"\"


class ProviderError(StockLensError):
    \"\"\"Data provider failed (network, auth, rate-limit)\"\"\"


class InsufficientDataError(StockLensError):
    \"\"\"Not enough price history to calculate indicator\"\"\"


class ScoringError(StockLensError):
    \"\"\"Signal scoring failed\"\"\"


class AgentError(StockLensError):
    \"\"\"LLM agent call failed\"\"\"
"""

# ── app/storage/schema.py ─────────────────────────────────────
FILES["app/storage/schema.py"] = """\
\"\"\"
DuckDB schema.
Run directly: python app/storage/schema.py
Or called automatically from app/storage/database.py on startup.
\"\"\"
from __future__ import annotations

SCHEMA_SQL = \"\"\"

-- ─────────────────────────────────────────────────────────────
-- MASTER SYMBOL LIST
-- ─────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS symbol (
    ticker      VARCHAR PRIMARY KEY,
    market      VARCHAR NOT NULL,        -- VN | US | HK | SG | JP
    name        VARCHAR,
    sector      VARCHAR,
    benchmark   VARCHAR,                 -- VNINDEX | SPY | HSI | STI
    active      BOOLEAN DEFAULT true,
    created_at  TIMESTAMP DEFAULT now()
);

-- ─────────────────────────────────────────────────────────────
-- OHLCV — daily prices
-- ─────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS price_daily (
    id          BIGINT PRIMARY KEY,
    ticker      VARCHAR NOT NULL REFERENCES symbol(ticker),
    trade_date  DATE    NOT NULL,
    open        DECIMAL(18,4),
    high        DECIMAL(18,4),
    low         DECIMAL(18,4),
    close       DECIMAL(18,4),
    adj_close   DECIMAL(18,4),
    volume      BIGINT,
    source      VARCHAR,
    UNIQUE (ticker, trade_date)
);

CREATE INDEX IF NOT EXISTS idx_price_ticker_date
    ON price_daily (ticker, trade_date DESC);

-- ─────────────────────────────────────────────────────────────
-- DIVIDENDS & CORPORATE ACTIONS
-- ─────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS dividend (
    id          BIGINT PRIMARY KEY,
    ticker      VARCHAR NOT NULL REFERENCES symbol(ticker),
    ex_date     DATE    NOT NULL,
    pay_date    DATE,
    amount      DECIMAL(18,4),
    currency    VARCHAR(3) DEFAULT 'VND',
    div_type    VARCHAR DEFAULT 'cash',
    UNIQUE (ticker, ex_date)
);

-- ─────────────────────────────────────────────────────────────
-- TECHNICAL INDICATORS (pre-computed daily)
-- ─────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS indicator_daily (
    id              BIGINT PRIMARY KEY,
    ticker          VARCHAR NOT NULL REFERENCES symbol(ticker),
    calc_date       DATE    NOT NULL,

    -- Trend
    ema_20          DECIMAL(18,4),
    ema_50          DECIMAL(18,4),
    ema_200         DECIMAL(18,4),
    adx_14          DECIMAL(8,4),
    golden_cross    BOOLEAN,
    death_cross     BOOLEAN,

    -- Momentum
    rsi_14          DECIMAL(8,4),
    macd_line       DECIMAL(18,6),
    macd_signal     DECIMAL(18,6),
    macd_hist       DECIMAL(18,6),
    stoch_k         DECIMAL(8,4),
    stoch_d         DECIMAL(8,4),
    cci_20          DECIMAL(10,4),
    williams_r      DECIMAL(8,4),

    -- Volatility
    bb_upper        DECIMAL(18,4),
    bb_middle       DECIMAL(18,4),
    bb_lower        DECIMAL(18,4),
    bb_pct_b        DECIMAL(8,4),
    atr_14          DECIMAL(18,4),

    -- Volume
    obv             BIGINT,
    vwap            DECIMAL(18,4),
    mfi_14          DECIMAL(8,4),

    -- Derived
    rs_score_6m     DECIMAL(8,4),
    rs_rank         INTEGER,
    dividend_yield  DECIMAL(8,4),
    yield_vs_rfr    DECIMAL(8,4),

    UNIQUE (ticker, calc_date)
);

CREATE INDEX IF NOT EXISTS idx_indicator_ticker_date
    ON indicator_daily (ticker, calc_date DESC);

-- ─────────────────────────────────────────────────────────────
-- SIGNAL OUTPUT
-- ─────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS signal_daily (
    id                  BIGINT PRIMARY KEY,
    ticker              VARCHAR NOT NULL REFERENCES symbol(ticker),
    signal_date         DATE    NOT NULL,
    market              VARCHAR,

    swing_score         DECIMAL(5,2),
    position_score      DECIMAL(5,2),
    composite_score     DECIMAL(5,2),

    recommendation      VARCHAR,
    breakdown           JSON,
    llm_explanation     TEXT,

    UNIQUE (ticker, signal_date)
);

CREATE INDEX IF NOT EXISTS idx_signal_date_score
    ON signal_daily (signal_date DESC, composite_score DESC);

-- ─────────────────────────────────────────────────────────────
-- MARKET EVENTS (Memory Tracker)
-- ─────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS market_event (
    id              BIGINT PRIMARY KEY,
    ticker          VARCHAR,
    event_date      DATE    NOT NULL,
    event_type      VARCHAR,
    sentiment       VARCHAR,
    headline        TEXT,
    summary_vi      VARCHAR(200),
    source          VARCHAR,
    url             TEXT,
    created_at      TIMESTAMP DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_event_ticker_date
    ON market_event (ticker, event_date DESC);

-- ─────────────────────────────────────────────────────────────
-- PORTFOLIO POSITIONS
-- ─────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS portfolio_position (
    id                  BIGINT PRIMARY KEY,
    ticker              VARCHAR NOT NULL REFERENCES symbol(ticker),
    market              VARCHAR,
    strategy_type       VARCHAR,
    entry_date          DATE,
    entry_price         DECIMAL(18,4),
    quantity            INTEGER,
    stop_loss           DECIMAL(18,4),
    target_price        DECIMAL(18,4),
    exit_date           DATE,
    exit_price          DECIMAL(18,4),
    weight_suggested    DECIMAL(5,4),
    status              VARCHAR DEFAULT 'open',
    notes               TEXT
);

-- ─────────────────────────────────────────────────────────────
-- BACKTEST RESULTS
-- ─────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS backtest_run (
    id              BIGINT PRIMARY KEY,
    run_at          TIMESTAMP DEFAULT now(),
    strategy_name   VARCHAR,
    market          VARCHAR,
    start_date      DATE,
    end_date        DATE,
    initial_capital DECIMAL(18,2),
    params          JSON,

    total_return    DECIMAL(10,4),
    cagr            DECIMAL(10,4),
    sharpe_ratio    DECIMAL(8,4),
    sortino_ratio   DECIMAL(8,4),
    max_drawdown    DECIMAL(8,4),
    win_rate        DECIMAL(8,4),
    total_trades    INTEGER,
    equity_curve    JSON
);

-- ─────────────────────────────────────────────────────────────
-- MARKET CONFIG
-- ─────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS market_config (
    market          VARCHAR PRIMARY KEY,
    benchmark       VARCHAR,
    risk_free_rate  DECIMAL(6,4),
    currency        VARCHAR(3),
    updated_at      TIMESTAMP DEFAULT now()
);

INSERT OR IGNORE INTO market_config VALUES
    ('VN', 'VNINDEX', 0.048, 'VND', now()),
    ('US', 'SPY',     0.043, 'USD', now()),
    ('HK', 'HSI',     0.042, 'HKD', now()),
    ('SG', 'STI',     0.037, 'SGD', now()),
    ('JP', 'NKY',     0.001, 'JPY', now());

-- ─────────────────────────────────────────────────────────────
-- INGESTION LOG
-- ─────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS ingestion_log (
    id              BIGINT PRIMARY KEY,
    ticker          VARCHAR,
    market          VARCHAR,
    data_type       VARCHAR,
    last_date       DATE,
    records_added   INTEGER DEFAULT 0,
    status          VARCHAR DEFAULT 'ok',
    error_msg       TEXT,
    run_at          TIMESTAMP DEFAULT now()
);

\"\"\"


def init_schema(conn=None) -> None:
    import duckdb
    from app.core.config import settings

    close_after = conn is None
    if conn is None:
        conn = duckdb.connect(settings.duckdb_path)
    try:
        conn.execute(SCHEMA_SQL)
        print("Schema initialised")
    finally:
        if close_after:
            conn.close()


if __name__ == "__main__":
    init_schema()
"""

# ── app/storage/database.py ───────────────────────────────────
FILES["app/storage/database.py"] = """\
from __future__ import annotations
from contextlib import contextmanager
from typing import Generator
import duckdb
from app.core.config import settings
from app.storage.schema import init_schema


def get_connection() -> duckdb.DuckDBPyConnection:
    return duckdb.connect(settings.duckdb_path)


@contextmanager
def db_session() -> Generator[duckdb.DuckDBPyConnection, None, None]:
    conn = get_connection()
    try:
        yield conn
    finally:
        conn.close()


def init_db() -> None:
    import os
    os.makedirs(os.path.dirname(settings.duckdb_path), exist_ok=True)
    conn = get_connection()
    init_schema(conn)
    conn.close()
"""

# ── app/providers/base.py ─────────────────────────────────────
FILES["app/providers/base.py"] = """\
from __future__ import annotations
from abc import ABC, abstractmethod
import pandas as pd


class BaseProvider(ABC):

    @abstractmethod
    def get_ohlcv(self, ticker: str, start: str, end: str) -> pd.DataFrame:
        \"\"\"Return DataFrame: trade_date, open, high, low, close, adj_close, volume\"\"\"

    @abstractmethod
    def get_dividends(self, ticker: str) -> pd.DataFrame:
        \"\"\"Return DataFrame: ex_date, pay_date, amount, currency\"\"\"

    def get_symbols(self, market: str) -> list[str]:
        raise NotImplementedError
"""

# ── app/providers/vn/vnstock_provider.py ──────────────────────
FILES["app/providers/vn/vnstock_provider.py"] = """\
from __future__ import annotations
import pandas as pd
from tenacity import retry, stop_after_attempt, wait_exponential
from app.providers.base import BaseProvider
from app.core.logging import logger


class VnstockProvider(BaseProvider):
    SOURCE = "VCI"

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(min=2, max=10))
    def get_ohlcv(self, ticker: str, start: str, end: str) -> pd.DataFrame:
        from vnstock import Vnstock
        logger.info(f"[vnstock] {ticker} {start} to {end}")
        stock = Vnstock().stock(symbol=ticker, source=self.SOURCE)
        df = stock.quote.history(start=start, end=end)
        return self._normalise(df)

    def get_dividends(self, ticker: str) -> pd.DataFrame:
        raise NotImplementedError("Use yfinance for VN dividends for now")

    def get_symbols(self, market: str = "HOSE") -> list[str]:
        from vnstock import Vnstock
        listing = Vnstock().stock(symbol="VCB", source=self.SOURCE).listing
        return listing.all_symbols()["ticker"].tolist()

    @staticmethod
    def _normalise(df: pd.DataFrame) -> pd.DataFrame:
        df = df.rename(columns={"time": "trade_date"})
        df["trade_date"] = pd.to_datetime(df["trade_date"]).dt.date
        df["adj_close"] = df["close"]
        return df[["trade_date","open","high","low","close","adj_close","volume"]].sort_values("trade_date").reset_index(drop=True)
"""

# ── app/providers/global_markets/yfinance_provider.py ─────────
FILES["app/providers/global_markets/yfinance_provider.py"] = """\
from __future__ import annotations
import pandas as pd
import yfinance as yf
from tenacity import retry, stop_after_attempt, wait_exponential
from app.providers.base import BaseProvider
from app.core.logging import logger


class YFinanceProvider(BaseProvider):

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(min=2, max=10))
    def get_ohlcv(self, ticker: str, start: str, end: str) -> pd.DataFrame:
        logger.info(f"[yfinance] {ticker} {start} to {end}")
        df = yf.download(ticker, start=start, end=end, auto_adjust=True, progress=False)
        return self._normalise(df)

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(min=2, max=10))
    def get_dividends(self, ticker: str) -> pd.DataFrame:
        divs = yf.Ticker(ticker).dividends.reset_index()
        divs.columns = ["ex_date", "amount"]
        divs["ex_date"] = pd.to_datetime(divs["ex_date"]).dt.date
        divs["pay_date"] = None
        divs["currency"] = "USD"
        return divs[["ex_date","pay_date","amount","currency"]]

    @staticmethod
    def _normalise(df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        df.index = pd.to_datetime(df.index).date
        df.index.name = "trade_date"
        df = df.reset_index()
        df.columns = [str(c[0]).lower() if isinstance(c, tuple) else str(c).lower() for c in df.columns]
        df["adj_close"] = df["close"]
        return df[["trade_date","open","high","low","close","adj_close","volume"]].sort_values("trade_date").reset_index(drop=True)
"""

# ── app/providers/global_markets/moomoo_provider.py ───────────
FILES["app/providers/global_markets/moomoo_provider.py"] = """\
from __future__ import annotations
import pandas as pd
from app.providers.base import BaseProvider
from app.core.config import settings
from app.core.logging import logger


class MoomooProvider(BaseProvider):
    \"\"\"
    Requires OpenD running: https://openapi.moomoo.com
    Ticker format: 'US.AAPL' | 'HK.00700' | 'SG.D05'
    \"\"\"

    def _ctx(self):
        from moomoo import OpenQuoteContext
        return OpenQuoteContext(host=settings.moomoo_host, port=settings.moomoo_port)

    def get_ohlcv(self, ticker: str, start: str, end: str) -> pd.DataFrame:
        from moomoo import KLType, AuType
        logger.info(f"[moomoo] {ticker} {start} to {end}")
        ctx = self._ctx()
        try:
            ret, df, _ = ctx.request_history_kline(
                code=ticker, start=start, end=end,
                ktype=KLType.K_DAY, autype=AuType.QFQ,
            )
            if ret != 0:
                raise ConnectionError(f"moomoo err {ret}: {df}")
            return self._normalise(df)
        finally:
            ctx.close()

    def get_dividends(self, ticker: str) -> pd.DataFrame:
        raise NotImplementedError

    @staticmethod
    def _normalise(df: pd.DataFrame) -> pd.DataFrame:
        df = df.rename(columns={"time_key": "trade_date"})
        df["trade_date"] = pd.to_datetime(df["trade_date"]).dt.date
        df["adj_close"] = df["close"]
        return df[["trade_date","open","high","low","close","adj_close","volume"]].sort_values("trade_date").reset_index(drop=True)
"""

# ── app/features/trend.py ─────────────────────────────────────
FILES["app/features/trend.py"] = """\
from __future__ import annotations
import pandas as pd
import pandas_ta as ta
from app.core.constants import EMA_SHORT, EMA_MID, EMA_LONG, ADX_PERIOD


def calc_trend(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["ema_20"]  = ta.ema(df["adj_close"], length=EMA_SHORT)
    df["ema_50"]  = ta.ema(df["adj_close"], length=EMA_MID)
    df["ema_200"] = ta.ema(df["adj_close"], length=EMA_LONG)

    adx = ta.adx(df["high"], df["low"], df["adj_close"], length=ADX_PERIOD)
    df["adx_14"] = adx[f"ADX_{ADX_PERIOD}"]

    prev = df["ema_20"].shift(1) - df["ema_50"].shift(1)
    curr = df["ema_20"] - df["ema_50"]
    df["golden_cross"] = (prev < 0) & (curr >= 0)
    df["death_cross"]  = (prev > 0) & (curr <= 0)
    return df
"""

# ── app/features/momentum.py ──────────────────────────────────
FILES["app/features/momentum.py"] = """\
from __future__ import annotations
import pandas as pd
import pandas_ta as ta
from app.core.constants import RSI_PERIOD, MACD_FAST, MACD_SLOW, MACD_SIGNAL, STOCH_K, STOCH_D


def calc_momentum(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["rsi_14"] = ta.rsi(df["adj_close"], length=RSI_PERIOD)

    macd = ta.macd(df["adj_close"], fast=MACD_FAST, slow=MACD_SLOW, signal=MACD_SIGNAL)
    df["macd_line"]   = macd[f"MACD_{MACD_FAST}_{MACD_SLOW}_{MACD_SIGNAL}"]
    df["macd_signal"] = macd[f"MACDs_{MACD_FAST}_{MACD_SLOW}_{MACD_SIGNAL}"]
    df["macd_hist"]   = macd[f"MACDh_{MACD_FAST}_{MACD_SLOW}_{MACD_SIGNAL}"]

    stoch = ta.stoch(df["high"], df["low"], df["adj_close"], k=STOCH_K, d=STOCH_D)
    df["stoch_k"] = stoch[f"STOCHk_{STOCH_K}_{STOCH_D}_3"]
    df["stoch_d"] = stoch[f"STOCHd_{STOCH_K}_{STOCH_D}_3"]

    df["cci_20"]     = ta.cci(df["high"], df["low"], df["adj_close"], length=20)
    df["williams_r"] = ta.willr(df["high"], df["low"], df["adj_close"], length=14)
    return df
"""

# ── app/features/volatility.py ────────────────────────────────
FILES["app/features/volatility.py"] = """\
from __future__ import annotations
import pandas as pd
import pandas_ta as ta
from app.core.constants import BB_PERIOD, BB_STD, ATR_PERIOD


def calc_volatility(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    bb = ta.bbands(df["adj_close"], length=BB_PERIOD, std=BB_STD)
    df["bb_upper"]  = bb[f"BBU_{BB_PERIOD}_{BB_STD}"]
    df["bb_middle"] = bb[f"BBM_{BB_PERIOD}_{BB_STD}"]
    df["bb_lower"]  = bb[f"BBL_{BB_PERIOD}_{BB_STD}"]
    df["bb_pct_b"]  = bb[f"BBP_{BB_PERIOD}_{BB_STD}"]
    df["atr_14"]    = ta.atr(df["high"], df["low"], df["adj_close"], length=ATR_PERIOD)
    return df
"""

# ── app/features/volume.py ────────────────────────────────────
FILES["app/features/volume.py"] = """\
from __future__ import annotations
import pandas as pd
import pandas_ta as ta


def calc_volume(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["obv"]    = ta.obv(df["adj_close"], df["volume"])
    df["vwap"]   = ta.vwap(df["high"], df["low"], df["adj_close"], df["volume"])
    df["mfi_14"] = ta.mfi(df["high"], df["low"], df["adj_close"], df["volume"], length=14)
    return df
"""

# ── app/features/relative_strength.py ────────────────────────
FILES["app/features/relative_strength.py"] = """\
from __future__ import annotations
import pandas as pd
from app.core.constants import RS_LOOKBACK_DAYS


def calc_rs_score(df: pd.DataFrame, ticker: str, conn) -> pd.DataFrame:
    \"\"\"
    RS Score = stock 6m return - benchmark 6m return.
    rs_rank filled in batch by scoring/screener.py.
    \"\"\"
    df = df.copy()
    df["rs_score_6m"] = df["adj_close"].pct_change(RS_LOOKBACK_DAYS) * 100
    df["rs_rank"] = None
    return df
"""

# ── app/features/dividend_filter.py ──────────────────────────
FILES["app/features/dividend_filter.py"] = """\
from __future__ import annotations
import pandas as pd


def calc_dividend_yield(df: pd.DataFrame, ticker: str, conn) -> pd.DataFrame:
    result = conn.execute(
        \"SELECT COALESCE(SUM(amount), 0) FROM dividend \"
        \"WHERE ticker = ? AND ex_date >= (CURRENT_DATE - INTERVAL 1 YEAR)\",
        [ticker],
    ).fetchone()
    ttm_div = float(result[0]) if result else 0.0

    mkt = conn.execute("SELECT market FROM symbol WHERE ticker = ?", [ticker]).fetchone()
    market = mkt[0] if mkt else "VN"
    rfr_row = conn.execute(
        "SELECT risk_free_rate FROM market_config WHERE market = ?", [market]
    ).fetchone()
    rfr = float(rfr_row[0]) * 100 if rfr_row else 4.8

    df = df.copy()
    df["dividend_yield"] = (ttm_div / df["adj_close"] * 100).round(4)
    df["yield_vs_rfr"]   = (df["dividend_yield"] - rfr).round(4)
    return df
"""

# ── app/features/pipeline.py ──────────────────────────────────
FILES["app/features/pipeline.py"] = """\
from __future__ import annotations
from datetime import date
import pandas as pd
from app.storage.database import db_session
from app.core.logging import logger


def run_feature_pipeline(ticker: str, calc_date: str | date | None = None) -> None:
    from app.features.trend import calc_trend
    from app.features.momentum import calc_momentum
    from app.features.volatility import calc_volatility
    from app.features.volume import calc_volume
    from app.features.relative_strength import calc_rs_score
    from app.features.dividend_filter import calc_dividend_yield

    with db_session() as conn:
        df = conn.execute(
            "SELECT trade_date, open, high, low, close, adj_close, volume "
            "FROM price_daily WHERE ticker = ? ORDER BY trade_date ASC",
            [ticker],
        ).df()

        if len(df) < 200:
            logger.warning(f"[features] {ticker}: only {len(df)} rows, need 200+")
            return

        df = calc_trend(df)
        df = calc_momentum(df)
        df = calc_volatility(df)
        df = calc_volume(df)
        df = calc_rs_score(df, ticker, conn)
        df = calc_dividend_yield(df, ticker, conn)

        target = str(calc_date) if calc_date else str(df["trade_date"].iloc[-1])
        row = df[df["trade_date"].astype(str) == target]
        if row.empty:
            logger.warning(f"[features] {ticker}: no row for {target}")
            return

        r = row.iloc[0]
        conn.execute(\"\"\"
            INSERT OR REPLACE INTO indicator_daily (
                ticker, calc_date,
                ema_20, ema_50, ema_200, adx_14, golden_cross, death_cross,
                rsi_14, macd_line, macd_signal, macd_hist,
                stoch_k, stoch_d, cci_20, williams_r,
                bb_upper, bb_middle, bb_lower, bb_pct_b, atr_14,
                obv, vwap, mfi_14,
                rs_score_6m, rs_rank, dividend_yield, yield_vs_rfr
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        \"\"\", [
            ticker, target,
            r.get("ema_20"), r.get("ema_50"), r.get("ema_200"),
            r.get("adx_14"), r.get("golden_cross"), r.get("death_cross"),
            r.get("rsi_14"), r.get("macd_line"), r.get("macd_signal"), r.get("macd_hist"),
            r.get("stoch_k"), r.get("stoch_d"), r.get("cci_20"), r.get("williams_r"),
            r.get("bb_upper"), r.get("bb_middle"), r.get("bb_lower"),
            r.get("bb_pct_b"), r.get("atr_14"),
            r.get("obv"), r.get("vwap"), r.get("mfi_14"),
            r.get("rs_score_6m"), r.get("rs_rank"),
            r.get("dividend_yield"), r.get("yield_vs_rfr"),
        ])
        logger.info(f"[features] {ticker} @ {target} saved")
"""

# ── app/scoring/composite_scorer.py ──────────────────────────
FILES["app/scoring/composite_scorer.py"] = """\
from __future__ import annotations
from dataclasses import dataclass
from app.core.config import settings
from app.core.constants import Recommendation, SCORE_THRESHOLDS


@dataclass
class SignalResult:
    ticker: str
    swing_score: float
    position_score: float
    composite_score: float
    recommendation: str
    breakdown: dict


def compute_composite(ticker: str, swing: float, position: float) -> SignalResult:
    composite = round(
        settings.swing_weight * swing + settings.position_weight * position, 2
    )
    if composite >= SCORE_THRESHOLDS[Recommendation.BUY]:
        rec = Recommendation.BUY
    elif composite >= SCORE_THRESHOLDS[Recommendation.WATCH]:
        rec = Recommendation.WATCH
    else:
        rec = Recommendation.AVOID

    return SignalResult(
        ticker=ticker,
        swing_score=round(swing, 2),
        position_score=round(position, 2),
        composite_score=composite,
        recommendation=rec,
        breakdown={
            "swing_contribution":    round(settings.swing_weight * swing, 2),
            "position_contribution": round(settings.position_weight * position, 2),
        },
    )
"""

# ── app/agents/base_agent.py ──────────────────────────────────
FILES["app/agents/base_agent.py"] = """\
from __future__ import annotations
import anthropic
from app.core.config import settings


class BaseAgent:
    def __init__(self) -> None:
        self._client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
        self.model = settings.anthropic_model

    def call(self, system: str, user: str, max_tokens: int = 1024) -> str:
        msg = self._client.messages.create(
            model=self.model,
            max_tokens=max_tokens,
            system=system,
            messages=[{"role": "user", "content": user}],
        )
        return msg.content[0].text
"""

# ── app/agents/prompt_templates ───────────────────────────────
FILES["app/agents/prompt_templates/explain_signal.md"] = """\
You are a Vietnamese stock market analyst. Given technical indicator data,
write 3-5 sentences in Vietnamese explaining why this stock received the recommendation.

Rules:
- Vietnamese, professional but accessible
- Reference specific values (e.g. "RSI dang o 47")
- Mention relative strength if significant
- Mention dividend yield vs risk-free rate if relevant
- Do NOT predict exact prices or guarantee future performance
- Max 150 words
"""

FILES["app/agents/prompt_templates/tag_news.md"] = """\
Classify this financial headline. Return ONLY valid JSON, no other text:

{
  "event_type": "dividend|earnings|macro|scandal|policy|other",
  "sentiment": "positive|negative|neutral",
  "summary_vi": "tom tat 1 cau tieng Viet toi da 15 tu"
}
"""

FILES["app/agents/prompt_templates/morning_report.md"] = """\
Write a morning stock briefing in Vietnamese for Telegram (Markdown format).

Format:
- 1 sentence on overall market
- Top picks as bullet list: ticker, score, 1-line reason
- 1 cautionary closing note
- Max 300 words
- Bold tickers: *VCB*
"""

FILES["app/agents/prompt_templates/qa_system.md"] = """\
You are a SQL assistant for a DuckDB stock database.
Convert natural language questions (Vietnamese or English) to DuckDB SELECT queries.
Return ONLY the SQL, no explanation.

Rules:
- SELECT only — no INSERT, UPDATE, DELETE
- Tables: symbol, price_daily, indicator_daily, signal_daily,
          market_event, dividend, portfolio_position, market_config
- For "hom nay" / "today" use CURRENT_DATE
- Default LIMIT 50
"""

# ── app/main.py ───────────────────────────────────────────────
FILES["app/main.py"] = """\
from __future__ import annotations
from contextlib import asynccontextmanager
from fastapi import FastAPI
from app.storage.database import init_db
from app.core.logging import logger


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting StockLens")
    init_db()
    yield
    logger.info("Shutting down StockLens")


app = FastAPI(
    title="StockLens API",
    description="Personal stock analysis — VN + Global",
    version="0.1.0",
    lifespan=lifespan,
)


@app.get("/health")
def health():
    return {"status": "ok"}
"""

# ── scripts/morning_report.py ─────────────────────────────────
FILES["scripts/morning_report.py"] = """\
\"\"\"Cron: 07:00 SGT — pull top signals, send Telegram report.\"\"\"
from __future__ import annotations
from datetime import date
from app.storage.database import db_session
from app.core.config import settings
from app.core.logging import logger


def run() -> None:
    today = date.today().isoformat()
    with db_session() as conn:
        rows = conn.execute(\"\"\"
            SELECT s.ticker, s.composite_score, s.recommendation,
                   s.swing_score, s.position_score, s.llm_explanation,
                   sym.name, sym.market
            FROM signal_daily s
            JOIN symbol sym ON s.ticker = sym.ticker
            WHERE s.signal_date = ?
            ORDER BY s.composite_score DESC
            LIMIT ?
        \"\"\", [today, settings.top_n_signals]).fetchall()

    if not rows:
        logger.warning(f"No signals for {today}")
        return

    from app.agents.report_writer import ReportWriter
    from app.services.notification_service import send_telegram

    report = ReportWriter().write(rows, report_date=today)
    if settings.enable_telegram:
        send_telegram(report)
    logger.info("Morning report sent")


if __name__ == "__main__":
    run()
"""

# ── .env.example ─────────────────────────────────────────────
FILES[".venv_quantx"] = """\
# Database
DUCKDB_PATH=data/duckdb/stocklens.duckdb

# Anthropic
ANTHROPIC_API_KEY=sk-ant-...
ANTHROPIC_MODEL=claude-sonnet-4-20250514

# Telegram
TELEGRAM_BOT_TOKEN=...
TELEGRAM_CHAT_ID=...

# moomoo OpenD (desktop gateway must be running)
MOOMOO_HOST=127.0.0.1
MOOMOO_PORT=11111

# Market config (update monthly)
VN_BENCHMARK=VNINDEX
US_BENCHMARK=SPY
VN_RISK_FREE_RATE=0.048
US_RISK_FREE_RATE=0.043

# Signal engine
TOP_N_SIGNALS=10
SWING_WEIGHT=0.40
POSITION_WEIGHT=0.60

# Feature flags
ENABLE_LLM_EXPLANATIONS=true
ENABLE_TELEGRAM=true
"""

# ── pyproject.toml ────────────────────────────────────────────
FILES["pyproject.toml"] = """\
[project]
name = "stocklens"
version = "0.1.0"
description = "Personal stock analysis — VN + Global markets"
requires-python = ">=3.12"

[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]

[tool.ruff]
line-length = 100

[tool.ruff.lint]
select = ["E", "F", "I"]
"""

# ── docker-compose.yml ────────────────────────────────────────
FILES["docker-compose.yml"] = """\
version: "3.9"
services:
  app:
    build: .
    ports:
      - "8000:8000"
    volumes:
      - ./data:/app/data
      - ./.env:/app/.venv_quantx
    command: uvicorn app.main:app --host 0.0.0.0 --port 8000
"""

# ── __init__.py stubs ─────────────────────────────────────────
for pkg in [
    "app/__init__.py",
    "app/api/__init__.py",
    "app/api/routes/__init__.py",
    "app/core/__init__.py",
    "app/providers/__init__.py",
    "app/providers/vn/__init__.py",
    "app/providers/global_markets/__init__.py",
    "app/providers/news/__init__.py",
    "app/ingestion/__init__.py",
    "app/storage/__init__.py",
    "app/storage/repositories/__init__.py",
    "app/features/__init__.py",
    "app/scoring/__init__.py",
    "app/backtesting/__init__.py",
    "app/agents/__init__.py",
    "app/services/__init__.py",
    "app/ui/__init__.py",
    "tests/__init__.py",
    "tests/test_providers/__init__.py",
    "tests/test_features/__init__.py",
    "tests/test_scoring/__init__.py",
    "tests/test_agents/__init__.py",
]:
    FILES[pkg] = ""

# ── Remaining stubs ───────────────────────────────────────────
STUBS = {
    "app/api/dependencies.py":                    "# DB session, auth stubs\n",
    "app/api/routes/signals.py":                  "# GET /signals/daily, /signals/{ticker}\n",
    "app/api/routes/market_data.py":              "# GET /prices, /dividends, /events\n",
    "app/api/routes/analysis.py":                 "# GET /analysis/{ticker}\n",
    "app/api/routes/backtest.py":                 "# POST /backtest/run\n",
    "app/api/routes/portfolio.py":                "# GET/POST /portfolio\n",
    "app/providers/vn/cafef_provider.py":         "# CafeF scraper — fallback price\n",
    "app/providers/news/cafef_news.py":           "# CafeF RSS/scraper\n",
    "app/providers/news/reuters_provider.py":     "# Reuters RSS\n",
    "app/ingestion/price_ingestion.py":           "# Batch pull + upsert OHLCV\n",
    "app/ingestion/dividend_ingestion.py":        "# Corporate actions ETL\n",
    "app/ingestion/news_ingestion.py":            "# News crawl + store raw\n",
    "app/ingestion/scheduler.py":                 "# APScheduler job definitions\n",
    "app/storage/repositories/price_repo.py":     "# CRUD for price_daily\n",
    "app/storage/repositories/indicator_repo.py": "# CRUD for indicator_daily\n",
    "app/storage/repositories/signal_repo.py":    "# CRUD for signal_daily\n",
    "app/storage/repositories/event_repo.py":     "# CRUD for market_event\n",
    "app/storage/repositories/portfolio_repo.py": "# CRUD for portfolio_position\n",
    "app/scoring/swing_scorer.py":                "# Short-term score (RSI+MACD+momentum)\n",
    "app/scoring/position_scorer.py":             "# Long-term score (trend+RS+dividend)\n",
    "app/scoring/screener.py":                    "# Filter universe -> top N candidates\n",
    "app/backtesting/engine.py":                  "# vectorbt wrapper\n",
    "app/backtesting/metrics.py":                 "# Sharpe, Sortino, MaxDD, CAGR\n",
    "app/backtesting/report.py":                  "# Generate backtest summary dict\n",
    "app/agents/explainer.py":                    "# Explain signal -> natural language\n",
    "app/agents/news_tagger.py":                  "# Tag headlines: type + sentiment\n",
    "app/agents/report_writer.py":                "# Generate morning Telegram report\n",
    "app/agents/qa_agent.py":                     "# Text-to-SQL Q&A over DuckDB\n",
    "app/services/signal_service.py":             "# Orchestrate: features -> score -> save\n",
    "app/services/market_data_service.py":        "# Unified data access across providers\n",
    "app/services/backtest_service.py":           "# Run backtest + store results\n",
    "app/services/notification_service.py":       "# Telegram bot sender\n",
    "app/services/market_config_service.py":      "# Manage risk-free rate, benchmarks\n",
    "app/ui/streamlit_app.py":                    "# Streamlit multi-page entry\n",
    "app/ui/pages/01_morning_feed.py":            "# Signal feed + filter pills\n",
    "app/ui/pages/02_stock_detail.py":            "# Candlestick + indicators + events\n",
    "app/ui/pages/03_backtest.py":                "# Equity curve + trade table\n",
    "app/ui/pages/04_portfolio.py":               "# Portfolio tracker\n",
    "app/ui/components/signal_card.py":           "# Reusable signal card widget\n",
    "app/ui/components/candlestick.py":           "# Plotly candlestick wrapper\n",
    "app/ui/components/indicator_bar.py":         "# Score breakdown bar chart\n",
    "scripts/sync_prices_vn.py":                  "# python scripts/sync_prices_vn.py\n",
    "scripts/sync_prices_global.py":              "# python scripts/sync_prices_global.py\n",
    "scripts/calc_indicators.py":                 "# python scripts/calc_indicators.py\n",
    "scripts/run_scoring.py":                     "# python scripts/run_scoring.py\n",
    "scripts/backfill_history.py":                "# python scripts/backfill_history.py --years 10\n",
    "tests/test_providers/test_vnstock.py":       "# pytest\n",
    "tests/test_providers/test_yfinance.py":      "# pytest\n",
    "tests/test_features/test_momentum.py":       "# pytest\n",
    "tests/test_features/test_rs.py":             "# pytest\n",
    "tests/test_scoring/test_composite.py":       "# pytest\n",
    "tests/test_agents/test_explainer.py":        "# pytest\n",
    "docs/architecture.md":                       "",
    "docs/roadmap.md":                            "",
    "docs/data_dictionary.md":                    "",
    "docs/signal_logic.md":                       "",
    "notebooks/01_data_exploration.ipynb":        "",
    "notebooks/02_indicator_validation.ipynb":    "",
    "notebooks/03_backtest_analysis.ipynb":       "",
    "README.md":                                  "",
    "logs/.gitkeep":                              "",
}
FILES.update(STUBS)


# ─────────────────────────────────────────────────────────────
# RUNNER
# ─────────────────────────────────────────────────────────────
def create_structure() -> None:
    for folder in FOLDERS:
        os.makedirs(os.path.join(BASE_DIR, folder), exist_ok=True)

    created = skipped = 0
    for file_path, content in FILES.items():
        path = os.path.join(BASE_DIR, file_path)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if not os.path.exists(path):
            with open(path, "w", encoding="utf-8") as f:
                f.write(content)
            created += 1
        else:
            skipped += 1

    print(f"\n  StockLens scaffold complete")
    print(f"   {len(FOLDERS)} folders")
    print(f"   {created} files created  |  {skipped} files skipped (already exist)")
    print("\nNext steps:")
    print("  2.  pip install -r requirements.txt")
    print("  3.  python app/storage/schema.py          # init DB")
    print("  4.  python scripts/backfill_history.py --market VN --years 10")
    print("  5.  streamlit run app/ui/streamlit_app.py")


if __name__ == "__main__":
    create_structure()
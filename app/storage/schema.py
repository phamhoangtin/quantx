# CREATE TABLE statements
"""
DuckDB schema — tất cả CREATE TABLE IF NOT EXISTS.

Chạy trực tiếp:
    python app/storage/schema.py

Hoặc tự động khi app khởi động qua app/storage/database.py → init_db()
"""
from __future__ import annotations

SCHEMA_SQL = """

-- ─────────────────────────────────────────────────────────────────────────────
-- SEQUENCES — auto-increment IDs
-- ─────────────────────────────────────────────────────────────────────────────
CREATE SEQUENCE IF NOT EXISTS seq_price;
CREATE SEQUENCE IF NOT EXISTS seq_dividend;
CREATE SEQUENCE IF NOT EXISTS seq_indicator;
CREATE SEQUENCE IF NOT EXISTS seq_signal;
CREATE SEQUENCE IF NOT EXISTS seq_event;
CREATE SEQUENCE IF NOT EXISTS seq_portfolio;
CREATE SEQUENCE IF NOT EXISTS seq_backtest;
CREATE SEQUENCE IF NOT EXISTS seq_ingestion_log;

-- ─────────────────────────────────────────────────────────────────────────────
-- SYMBOL — danh sách mã chứng khoán
-- ─────────────────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS symbol (
    ticker      VARCHAR PRIMARY KEY,
    market      VARCHAR NOT NULL,   -- VN | US | HK | SG | JP
    name        VARCHAR,
    sector      VARCHAR,
    benchmark   VARCHAR,            -- VNINDEX | SPY | HSI | STI | NKY
    active      BOOLEAN DEFAULT true,
    created_at  TIMESTAMP DEFAULT now()
);

-- ─────────────────────────────────────────────────────────────────────────────
-- PRICE_DAILY — OHLCV hàng ngày
-- ─────────────────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS price_daily (
    id          BIGINT PRIMARY KEY,
    ticker      VARCHAR NOT NULL REFERENCES symbol(ticker),
    trade_date  DATE    NOT NULL,
    open        DECIMAL(18,4),
    high        DECIMAL(18,4),
    low         DECIMAL(18,4),
    close       DECIMAL(18,4),
    adj_close   DECIMAL(18,4),      -- đã điều chỉnh split + dividend
    volume      BIGINT,
    source      VARCHAR,            -- vnstock | moomoo | yfinance
    UNIQUE (ticker, trade_date)
);

CREATE INDEX IF NOT EXISTS idx_price_ticker_date
    ON price_daily (ticker, trade_date DESC);

-- ─────────────────────────────────────────────────────────────────────────────
-- DIVIDEND — lịch sử chia cổ tức & corporate actions
-- ─────────────────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS dividend (
    id          BIGINT PRIMARY KEY,
    ticker      VARCHAR NOT NULL REFERENCES symbol(ticker),
    ex_date     DATE    NOT NULL,
    pay_date    DATE,
    amount      DECIMAL(18,4),
    currency    VARCHAR(3) DEFAULT 'VND',
    div_type    VARCHAR   DEFAULT 'cash',   -- cash | stock | special
    UNIQUE (ticker, ex_date)
);

-- ─────────────────────────────────────────────────────────────────────────────
-- INDICATOR_DAILY — technical indicators (pre-computed, không tính on-the-fly)
-- ─────────────────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS indicator_daily (
    id              BIGINT PRIMARY KEY,
    ticker          VARCHAR NOT NULL REFERENCES symbol(ticker),
    calc_date       DATE    NOT NULL,

    -- Trend
    ema_20          DECIMAL(18,4),
    ema_50          DECIMAL(18,4),
    ema_200         DECIMAL(18,4),
    adx_14          DECIMAL(8,4),
    golden_cross    BOOLEAN,        -- ema_20 vừa cắt lên trên ema_50
    death_cross     BOOLEAN,        -- ema_20 vừa cắt xuống dưới ema_50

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
    bb_pct_b        DECIMAL(8,4),   -- vị trí giá trong dải BB (0=lower, 1=upper)
    atr_14          DECIMAL(18,4),

    -- Volume
    obv             BIGINT,
    vwap            DECIMAL(18,4),
    mfi_14          DECIMAL(8,4),   -- Money Flow Index

    -- Derived / special
    rs_score_6m     DECIMAL(8,4),   -- % outperform vs benchmark 126 ngày
    rs_rank         INTEGER,        -- rank trong universe (1 = mạnh nhất)
    dividend_yield  DECIMAL(8,4),   -- TTM dividend yield %
    yield_vs_rfr    DECIMAL(8,4),   -- dividend_yield - risk_free_rate

    UNIQUE (ticker, calc_date)
);

CREATE INDEX IF NOT EXISTS idx_indicator_ticker_date
    ON indicator_daily (ticker, calc_date DESC);

-- ─────────────────────────────────────────────────────────────────────────────
-- SIGNAL_DAILY — output của scoring engine
-- ─────────────────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS signal_daily (
    id                  BIGINT PRIMARY KEY,
    ticker              VARCHAR NOT NULL REFERENCES symbol(ticker),
    signal_date         DATE    NOT NULL,
    market              VARCHAR,

    swing_score         DECIMAL(5,2),   -- 0-100: short-term timing (1-4 tuần)
    position_score      DECIMAL(5,2),   -- 0-100: long-term quality (1-3 tháng)
    composite_score     DECIMAL(5,2),   -- 0.4*swing + 0.6*position

    recommendation      VARCHAR,        -- BUY | WATCH | AVOID
    breakdown           JSON,           -- đóng góp từng indicator
    llm_explanation     TEXT,           -- giải thích tiếng Việt từ LLM agent

    UNIQUE (ticker, signal_date)
);

CREATE INDEX IF NOT EXISTS idx_signal_date_score
    ON signal_daily (signal_date DESC, composite_score DESC);

-- ─────────────────────────────────────────────────────────────────────────────
-- MARKET_EVENT — Memory Tracker: events pinned lên price chart
-- ─────────────────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS market_event (
    id              BIGINT PRIMARY KEY,
    ticker          VARCHAR,            -- NULL = macro event (không gắn mã cụ thể)
    event_date      DATE    NOT NULL,
    event_type      VARCHAR,            -- dividend | earnings | macro | scandal | policy | other
    sentiment       VARCHAR,            -- positive | negative | neutral
    headline        TEXT,
    summary_vi      VARCHAR(200),       -- tóm tắt 1 câu tiếng Việt từ LLM
    source          VARCHAR,            -- cafef | reuters | vnexpress | manual
    url             TEXT,
    created_at      TIMESTAMP DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_event_ticker_date
    ON market_event (ticker, event_date DESC);

-- ─────────────────────────────────────────────────────────────────────────────
-- PORTFOLIO_POSITION — danh mục của user
-- ─────────────────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS portfolio_position (
    id                  BIGINT PRIMARY KEY,
    ticker              VARCHAR NOT NULL REFERENCES symbol(ticker),
    market              VARCHAR,
    strategy_type       VARCHAR,            -- swing | position
    entry_date          DATE,
    entry_price         DECIMAL(18,4),
    quantity            INTEGER,
    stop_loss           DECIMAL(18,4),
    target_price        DECIMAL(18,4),
    exit_date           DATE,
    exit_price          DECIMAL(18,4),
    weight_suggested    DECIMAL(5,4),       -- % danh mục (cho Markowitz sau này)
    status              VARCHAR DEFAULT 'open',  -- open | closed
    notes               TEXT
);

-- ─────────────────────────────────────────────────────────────────────────────
-- BACKTEST_RUN — kết quả backtesting
-- ─────────────────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS backtest_run (
    id              BIGINT PRIMARY KEY,
    run_at          TIMESTAMP DEFAULT now(),
    strategy_name   VARCHAR,
    market          VARCHAR,
    start_date      DATE,
    end_date        DATE,
    initial_capital DECIMAL(18,2),
    params          JSON,               -- params của strategy

    -- Performance metrics
    total_return    DECIMAL(10,4),      -- %
    cagr            DECIMAL(10,4),      -- %
    sharpe_ratio    DECIMAL(8,4),
    sortino_ratio   DECIMAL(8,4),
    max_drawdown    DECIMAL(8,4),       -- %
    win_rate        DECIMAL(8,4),       -- %
    total_trades    INTEGER,

    equity_curve    JSON                -- [{date, value}, ...] cho chart
);

-- ─────────────────────────────────────────────────────────────────────────────
-- MARKET_CONFIG — risk-free rate & benchmark theo thị trường
-- Cập nhật thủ công hàng tháng
-- ─────────────────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS market_config (
    market          VARCHAR PRIMARY KEY,    -- VN | US | HK | SG | JP
    benchmark       VARCHAR,
    risk_free_rate  DECIMAL(6,4),           -- dạng decimal: 0.048 = 4.8%
    currency        VARCHAR(3),
    updated_at      TIMESTAMP DEFAULT now()
);

-- Seed data — cập nhật risk_free_rate hàng tháng theo thực tế
INSERT OR IGNORE INTO market_config VALUES
    ('VN', 'VNINDEX', 0.048, 'VND', now()),   -- SBV 12-month deposit
    ('US', 'SPY',     0.043, 'USD', now()),   -- Fed funds rate
    ('HK', 'HSI',     0.042, 'HKD', now()),
    ('SG', 'STI',     0.037, 'SGD', now()),
    ('JP', 'NKY',     0.001, 'JPY', now());

-- ─────────────────────────────────────────────────────────────────────────────
-- INGESTION_LOG — audit trail cho mọi ETL job
-- ─────────────────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS ingestion_log (
    id              BIGINT PRIMARY KEY,
    ticker          VARCHAR,
    market          VARCHAR,
    data_type       VARCHAR,            -- price | dividend | indicator | signal | news
    last_date       DATE,               -- ngày dữ liệu mới nhất đã sync
    records_added   INTEGER DEFAULT 0,
    status          VARCHAR DEFAULT 'ok',    -- ok | error | partial
    error_msg       TEXT,
    run_at          TIMESTAMP DEFAULT now()
);

"""


def init_schema(conn=None) -> None:
    """
    Tạo tất cả tables. Idempotent — safe để chạy nhiều lần.

    Args:
        conn: DuckDB connection. Nếu None, tự mở từ settings.
    """
    import duckdb
    from app.core.config import settings

    close_after = conn is None
    if conn is None:
        import os
        os.makedirs(os.path.dirname(settings.duckdb_path), exist_ok=True)
        conn = duckdb.connect(settings.duckdb_path)

    try:
        conn.execute(SCHEMA_SQL)
        _print_summary(conn)
    finally:
        if close_after:
            conn.close()


def _print_summary(conn) -> None:
    tables = conn.execute(
        "SELECT table_name FROM information_schema.tables "
        "WHERE table_schema = 'main' ORDER BY table_name"
    ).fetchall()

    print(f"\n✅ Schema ready — {len(tables)} tables")
    for (name,) in tables:
        count = conn.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0]
        suffix = f"  ({count} rows)" if count > 0 else ""
        print(f"   {name}{suffix}")


if __name__ == "__main__":
    init_schema()

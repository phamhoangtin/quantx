# CREATE TABLE statements
"""
DuckDB schema — v2 (plan v2: scoring variant theo market, hard filters,
~50 cột indicators, adjusted close rule, Hurst on-demand).

Chạy trực tiếp:
    python app/storage/schema.py

Hoặc tự động khi app khởi động qua app/storage/database.py → init_db()

`init_schema()` idempotent:
  - Detect schema v1 cũ (qua sự hiện diện của cột `golden_cross`) → DROP
    indicator_daily + signal_daily để recreate theo v2.
  - ALTER market_config thêm 2 cột mới (idempotent).
  - Re-seed market_config với scoring_variant + liquidity_threshold.
  - CREATE TABLE IF NOT EXISTS cho mọi bảng còn lại.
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
-- INDICATOR_DAILY — technical indicators v2 (~50 cột, dùng adj_close)
-- ─────────────────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS indicator_daily (
    id              BIGINT PRIMARY KEY,
    ticker          VARCHAR NOT NULL REFERENCES symbol(ticker),
    calc_date       DATE    NOT NULL,

    -- Trend
    ema_20                      DECIMAL(18,4),
    ema_50                      DECIMAL(18,4),
    ema_200                     DECIMAL(18,4),
    sma_50                      DECIMAL(18,4),
    sma_200                     DECIMAL(18,4),
    adx_14                      DECIMAL(8,4),
    ema20_above_ema50           BOOLEAN,
    ema50_above_ema200          BOOLEAN,
    trend_alignment_flag        BOOLEAN,    -- ema_20 > ema_50 > ema_200

    -- Momentum
    rsi_14                      DECIMAL(8,4),
    macd_line                   DECIMAL(18,6),
    macd_signal                 DECIMAL(18,6),
    macd_hist                   DECIMAL(18,6),
    macd_hist_cross_positive    BOOLEAN,    -- EVENT: hist_t > 0 AND hist_t-1 <= 0
    macd_bullish_cross          BOOLEAN,    -- EVENT: macd_line cross trên macd_signal
    stoch_k                     DECIMAL(8,4),
    stoch_d                     DECIMAL(8,4),
    stoch_oversold_cross        BOOLEAN,    -- EVENT: K cross trên D & min(K_3d) < 20
    cci_20                      DECIMAL(10,4),

    -- Volatility
    bb_upper                    DECIMAL(18,4),
    bb_middle                   DECIMAL(18,4),
    bb_lower                    DECIMAL(18,4),
    bb_pct_b                    DECIMAL(10,4),
    bb_width                    DECIMAL(10,4),
    atr_14                      DECIMAL(18,4),
    atr_pct                     DECIMAL(10,4),     -- atr_14 / close
    volatility_20d              DECIMAL(10,6),     -- stdev(daily returns) 20d
    volatility_60d              DECIMAL(10,6),     -- stdev(daily returns) 60d
    ann_volatility_20d          DECIMAL(10,6),     -- volatility_20d * sqrt(252)

    -- Volume
    obv                         BIGINT,
    vwap_20d                    DECIMAL(18,4),
    mfi_14                      DECIMAL(8,4),
    avg_volume_20d              DECIMAL(20,4),
    avg_volume_60d              DECIMAL(20,4),
    avg_value_20d               DECIMAL(20,4),     -- avg(close * volume) 20d, đơn vị tiền
    avg_value_60d               DECIMAL(20,4),
    volume_ratio_20d            DECIMAL(10,4),     -- volume / avg_volume_20d

    -- Returns
    return_1w                   DECIMAL(10,4),     -- % over 5 trading days
    return_1m                   DECIMAL(10,4),     -- % over 21 trading days
    return_3m                   DECIMAL(10,4),     -- % over 63 trading days
    return_6m                   DECIMAL(10,4),     -- % over 126 trading days
    return_1y                   DECIMAL(10,4),     -- % over 252 trading days

    -- Relative strength (vs benchmark)
    rs_score_3m                 DECIMAL(10,4),     -- stock_return_3m - benchmark_return_3m
    rs_score_6m                 DECIMAL(10,4),
    rs_rank_3m                  INTEGER,           -- percentile 0-100 trong universe
    rs_rank_6m                  INTEGER,

    -- Risk
    rolling_high_252d           DECIMAL(18,4),
    rolling_low_252d            DECIMAL(18,4),
    distance_52w_high           DECIMAL(10,4),     -- (close - high_252) / high_252
    distance_52w_low            DECIMAL(10,4),
    current_drawdown            DECIMAL(10,4),     -- distance_52w_high (alias)
    max_drawdown_252d           DECIMAL(10,4),     -- worst drawdown trong 252d
    gap_pct                     DECIMAL(10,4),     -- (open - prev_close) / prev_close
    abnormal_return_flag        BOOLEAN,           -- |return_1d| > threshold (today)
    abnormal_volume_flag        BOOLEAN,           -- volume > 5x avg_volume_20d
    data_quality_flag           BOOLEAN,           -- gap, missing, outlier → exclude

    -- Dividend
    dividend_yield              DECIMAL(8,4),
    yield_vs_rfr                DECIMAL(8,4),
    yield_above_rfr_flag        BOOLEAN,

    UNIQUE (ticker, calc_date)
);

CREATE INDEX IF NOT EXISTS idx_indicator_ticker_date
    ON indicator_daily (ticker, calc_date DESC);

-- ─────────────────────────────────────────────────────────────────────────────
-- SIGNAL_DAILY — output của scoring engine v2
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
    score_components    JSON,           -- breakdown 4 component swing + 4 position
                                        -- + filters_passed/failures + hurst metadata
    llm_explanation     TEXT,           -- giải thích tiếng Việt từ LLM agent

    UNIQUE (ticker, signal_date)
);

CREATE INDEX IF NOT EXISTS idx_signal_date_score
    ON signal_daily (signal_date DESC, composite_score DESC);

-- ─────────────────────────────────────────────────────────────────────────────
-- INDICATOR_HURST — Hurst on-demand cho BUY/WATCH list
-- (Không bulk compute toàn universe — chỉ cho mã có recommendation IN BUY/WATCH)
-- ─────────────────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS indicator_hurst (
    ticker          VARCHAR NOT NULL REFERENCES symbol(ticker),
    market          VARCHAR NOT NULL,
    calc_date       DATE    NOT NULL,
    lookback_days   INTEGER NOT NULL DEFAULT 252,
    hurst_value     DOUBLE  NOT NULL,
    regime          VARCHAR NOT NULL,        -- mean_revert | random | trending
    confidence      VARCHAR NOT NULL,        -- high | medium | low
    computed_at     TIMESTAMP DEFAULT now(),
    UNIQUE (ticker, calc_date, lookback_days)
);

CREATE INDEX IF NOT EXISTS idx_hurst_ticker_date
    ON indicator_hurst (ticker, calc_date DESC);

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
    bucket              VARCHAR NOT NULL DEFAULT 'core'   -- core | sleeve (core-satellite split)
                        CHECK (bucket IN ('core', 'sleeve')),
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
-- SLEEVE_CAPITAL_LEDGER — nguồn vốn NGOẠI SINH được cấp cho sleeve (asymmetric funding).
-- Chỉ 2 event_type: 'alloc' (phân bổ ban đầu 1 lần) và 'external_deposit' (tiền ngoài).
-- TUYỆT ĐỐI KHÔNG refill sleeve từ core — core không bao giờ xuất hiện như nguồn ở đây.
--
-- Lãi/lỗ đã chốt của sleeve KHÔNG ghi vào bảng này. Nó được tính on-the-fly từ
-- `portfolio_position` bucket='sleeve' status='closed' → (exit_price - entry_price)*quantity.
-- Lý do: ledger là sự thật do user nhập tay, realized P&L là sự thật dẫn xuất từ position.
-- Ghi cả hai chỗ = double-source, lệch nhau lúc nào không biết (xem AGENTS.md).
--
--     sleeve_entitlement = SUM(sleeve_capital_ledger.amount) + realized_pnl(sleeve đã đóng)
-- ─────────────────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS sleeve_capital_ledger (
    id              BIGINT PRIMARY KEY,
    event_date      DATE NOT NULL,
    event_type      VARCHAR NOT NULL        -- alloc | external_deposit
                    CHECK (event_type IN ('alloc', 'external_deposit')),
    amount          DECIMAL(18,2) NOT NULL,
    note            TEXT,
    created_at      TIMESTAMP DEFAULT now()
);

-- ─────────────────────────────────────────────────────────────────────────────
-- POSITION_RECLASSIFICATION_LOG — audit mọi lần đổi bucket của 1 position.
-- Reclassify là sự kiện CÓ LOG + bắt buộc reason (chống né stop bằng cách đổi nhãn
-- sleeve → core để "khỏi phải cắt lỗ theo kỷ luật sleeve").
-- ─────────────────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS position_reclassification_log (
    id              BIGINT PRIMARY KEY,
    position_id     BIGINT NOT NULL REFERENCES portfolio_position(id),
    from_bucket     VARCHAR NOT NULL CHECK (from_bucket IN ('core', 'sleeve')),
    to_bucket       VARCHAR NOT NULL CHECK (to_bucket IN ('core', 'sleeve')),
    reason          TEXT NOT NULL,          -- BẮT BUỘC — không cho reclassify không lý do
    reclassified_at TIMESTAMP DEFAULT now()
);

-- ─────────────────────────────────────────────────────────────────────────────
-- WATCHLIST — danh sách mã DO USER tự chọn theo dõi.
--
-- KHÁC với cohort WATCH của scorer: `signal_daily.recommendation='WATCH'` là ý
-- kiến của máy, tính lại mỗi phiên và tự biến mất; bảng này là ý muốn của người,
-- chỉ đổi khi user thêm/xoá. Màn Theo dõi hiện danh sách này, kèm gợi ý từ cohort
-- WATCH để one-click thêm vào — hai nguồn tách bạch, không trộn.
--
-- ĐƠN VỊ GIÁ: `target_price` là VND THẬT (giống portfolio_position, xem AGENTS.md)
-- — user nhập đúng con số nhìn thấy ở broker, không phải nghìn-VND của price_daily.
-- ─────────────────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS watchlist (
    id              BIGINT PRIMARY KEY,
    ticker          VARCHAR NOT NULL UNIQUE REFERENCES symbol(ticker),
    market          VARCHAR,
    added_date      DATE NOT NULL DEFAULT current_date,
    target_price    DECIMAL(18,4),      -- VND thật, KHÔNG phải nghìn-VND
    note            TEXT,
    created_at      TIMESTAMP DEFAULT now()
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
-- v2: thêm scoring_variant + liquidity_threshold
-- ─────────────────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS market_config (
    market               VARCHAR PRIMARY KEY,    -- VN | US | HK | SG | JP
    benchmark            VARCHAR,
    risk_free_rate       DECIMAL(6,4),           -- decimal: 0.048 = 4.8%
    currency             VARCHAR(3),
    scoring_variant      VARCHAR,                -- 'income' | 'growth'
    liquidity_threshold  DOUBLE,                 -- avg_value_20d threshold (đơn vị tiền)
    updated_at           TIMESTAMP DEFAULT now()
);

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


# ─────────────────────────────────────────────────────────────────────────────
# Market config seed data — driven by Python để dùng được dynamic insert/update
# ─────────────────────────────────────────────────────────────────────────────
MARKET_CONFIG_SEED: list[dict] = [
    {
        "market": "VN",
        "benchmark": "VNINDEX",
        "risk_free_rate": 0.048,
        "currency": "VND",
        "scoring_variant": "income",
        # avg_value_20d = raw_close × volume. vnstock trả VN close ở đơn vị nghìn-VND
        # (FPT close=73 ⇔ 73,000 VND) → avg_value_20d cũng ở đơn vị nghìn-VND.
        # 2 tỷ VND/ngày = 2,000,000,000 VND = 2,000,000 nghìn-VND.
        "liquidity_threshold": 2_000_000.0,       # 2 tỷ VND/ngày (đơn vị: nghìn-VND)
    },
    {
        "market": "US",
        "benchmark": "SPY.US",
        "risk_free_rate": 0.043,
        "currency": "USD",
        "scoring_variant": "growth",
        "liquidity_threshold": 5_000_000.0,        # 5M USD/ngày
    },
    {
        "market": "HK",
        "benchmark": "^HSI",
        "risk_free_rate": 0.042,
        "currency": "HKD",
        "scoring_variant": "growth",
        "liquidity_threshold": 10_000_000.0,       # 10M HKD/ngày
    },
    {
        "market": "SG",
        "benchmark": "^STI",
        "risk_free_rate": 0.037,
        "currency": "SGD",
        "scoring_variant": "growth",
        "liquidity_threshold": 1_000_000.0,        # 1M SGD/ngày
    },
    {
        "market": "JP",
        "benchmark": "^N225",
        "risk_free_rate": 0.001,
        "currency": "JPY",
        "scoring_variant": "growth",
        "liquidity_threshold": 100_000_000.0,      # 100M JPY/ngày
    },
]


def init_schema(conn=None) -> None:
    """
    Tạo / migrate schema. Idempotent — safe để chạy nhiều lần.

    Bước:
      1. Migrate v1 → v2 (drop indicator_daily + signal_daily nếu còn schema cũ).
      2. Migrate market_config thêm 2 cột mới (idempotent).
      3. Run SCHEMA_SQL → CREATE TABLE IF NOT EXISTS.
      4. Re-seed market_config với scoring_variant + liquidity_threshold.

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
        _migrate_v1_to_v2(conn)
        _alter_market_config(conn)
        _alter_portfolio_position(conn)
        conn.execute(SCHEMA_SQL)
        _seed_market_config(conn)
        _print_summary(conn)
    finally:
        if close_after:
            conn.close()


def _migrate_v1_to_v2(conn) -> None:
    """
    Drop indicator_daily + signal_daily nếu vẫn theo schema v1.
    Detection: cột `golden_cross` chỉ tồn tại trong v1.
    """
    indicator_v1 = _has_column(conn, "indicator_daily", "golden_cross")
    signal_v1 = _has_column(conn, "signal_daily", "breakdown") and not _has_column(
        conn, "signal_daily", "score_components"
    )

    if indicator_v1:
        rows = conn.execute("SELECT COUNT(*) FROM indicator_daily").fetchone()[0]
        print(f"⚠️  Detected indicator_daily v1 ({rows} rows) — dropping for v2 schema")
        conn.execute("DROP TABLE indicator_daily")

    if signal_v1:
        rows = conn.execute("SELECT COUNT(*) FROM signal_daily").fetchone()[0]
        print(f"⚠️  Detected signal_daily v1 ({rows} rows) — dropping for v2 schema")
        conn.execute("DROP TABLE signal_daily")


def _alter_market_config(conn) -> None:
    """Add scoring_variant + liquidity_threshold nếu chưa có."""
    if not _table_exists(conn, "market_config"):
        return

    if not _has_column(conn, "market_config", "scoring_variant"):
        conn.execute("ALTER TABLE market_config ADD COLUMN scoring_variant VARCHAR")
    if not _has_column(conn, "market_config", "liquidity_threshold"):
        conn.execute("ALTER TABLE market_config ADD COLUMN liquidity_threshold DOUBLE")


def _alter_portfolio_position(conn) -> None:
    """
    Add cột `bucket` (core/sleeve) cho portfolio_position nếu chưa có. Backfill row cũ = 'core'.

    CHỈ ALTER — KHÔNG drop-recreate (bảng có thể chứa position thật). CHECK constraint
    (bucket IN ('core','sleeve')) chỉ áp cho fresh install qua SCHEMA_SQL; với bảng cũ,
    ràng buộc giá trị do repository layer + DEFAULT đảm nhiệm (DuckDB không add CHECK qua ALTER).
    """
    if not _table_exists(conn, "portfolio_position"):
        return
    if not _has_column(conn, "portfolio_position", "bucket"):
        # DuckDB KHÔNG hỗ trợ ADD COLUMN kèm NOT NULL/DEFAULT/CHECK → thêm cột trơn rồi
        # backfill 'core'. Ràng buộc giá trị do repository layer đảm nhiệm cho bảng đã tồn tại.
        conn.execute("ALTER TABLE portfolio_position ADD COLUMN bucket VARCHAR")
        conn.execute(
            "UPDATE portfolio_position SET bucket = 'core' WHERE bucket IS NULL"
        )


def _seed_market_config(conn) -> None:
    """
    Upsert 5 markets vào market_config — luôn refresh để pick up thay đổi
    risk-free rate / benchmark / threshold.
    """
    for row in MARKET_CONFIG_SEED:
        conn.execute(
            """
            INSERT INTO market_config
                (market, benchmark, risk_free_rate, currency,
                 scoring_variant, liquidity_threshold, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, now())
            ON CONFLICT (market) DO UPDATE SET
                benchmark           = excluded.benchmark,
                risk_free_rate      = excluded.risk_free_rate,
                currency            = excluded.currency,
                scoring_variant     = excluded.scoring_variant,
                liquidity_threshold = excluded.liquidity_threshold,
                updated_at          = now()
            """,
            [
                row["market"],
                row["benchmark"],
                row["risk_free_rate"],
                row["currency"],
                row["scoring_variant"],
                row["liquidity_threshold"],
            ],
        )


def _table_exists(conn, table_name: str) -> bool:
    row = conn.execute(
        """
        SELECT 1 FROM information_schema.tables
        WHERE table_schema = 'main' AND table_name = ?
        """,
        [table_name],
    ).fetchone()
    return row is not None


def _has_column(conn, table_name: str, column_name: str) -> bool:
    if not _table_exists(conn, table_name):
        return False
    row = conn.execute(
        """
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'main'
          AND table_name = ?
          AND column_name = ?
        """,
        [table_name, column_name],
    ).fetchone()
    return row is not None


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

"""
Backtesting engine — vectorbt-primary equal-weight basket simulator.

Dùng cho OOS A/B validation: mua 1 rổ equal-weight tại 1 ngày as-of, giữ H phiên,
đo giá trị danh mục + return từng mã.

Engine chính = vectorbt (vbt.Portfolio.from_orders). Nếu vectorbt import/chạy lỗi
(vd version drift với numpy) → fallback pandas thuần với cùng interface. Verdict A/B
đọc metric từ dict `stats` (vbt) hoặc `metrics.compute_metrics` (fallback).

QUAN TRỌNG: price_daily.adj_close là DECIMAL → build_price_matrix ép float trước khi
đưa vào numpy/vbt (nếu không numpy math sẽ vỡ).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

import numpy as np
import pandas as pd

from app.core.logging import logger
from app.storage.repositories.price_repo import PriceRepository
from app.backtesting import metrics as _metrics


@dataclass
class BasketResult:
    equity_curve: pd.Series            # index=date, value=giá trị danh mục (float)
    per_ticker_return: pd.Series       # ticker -> holding-period return (%)
    n_assets: int                      # số mã có baseline hợp lệ (đã vào rổ)
    n_dropped: int                     # số mã bị loại (thiếu giá baseline as-of)
    start_date: date | None
    end_date: date | None
    realized_horizon: int              # số phiên thực tế đã giữ (có thể < H nếu holdout ngắn)
    engine: str                        # 'vectorbt' | 'pandas'
    stats: dict = field(default_factory=dict)


def build_price_matrix(
    conn,
    tickers: list[str],
    start: str,
    end: str,
) -> pd.DataFrame:
    """
    Wide adj_close matrix cho danh sách ticker trong [start, end].

    Returns:
        DataFrame index=DatetimeIndex(trade_date) ASC (union mọi ticker),
        columns=ticker, values=float(adj_close). NaN nơi ticker không có giá
        (delisted/halted). Row đầu = ngày as-of (baseline).
    """
    price_repo = PriceRepository(conn)
    series_by_ticker: dict[str, pd.Series] = {}

    for ticker in dict.fromkeys(tickers):   # dedupe, giữ thứ tự
        df = price_repo.get_df(ticker, start=start, end=end)
        if df.empty:
            continue
        s = pd.Series(
            df["adj_close"].astype(float).values,
            index=pd.to_datetime(df["trade_date"]),
            name=ticker,
        )
        # loại trùng ngày (giữ bản cuối) rồi sort
        s = s[~s.index.duplicated(keep="last")].sort_index()
        series_by_ticker[ticker] = s

    if not series_by_ticker:
        return pd.DataFrame()

    matrix = pd.DataFrame(series_by_ticker).sort_index()
    return matrix


def simulate_equal_weight_basket(
    price_matrix: pd.DataFrame,
    *,
    hold_days: int | None = None,
    initial_capital: float = 100_000_000,
    commission_bps: float = 0.0,
    risk_free_rate: float = 0.048,
) -> BasketResult:
    """
    Mua equal-weight toàn bộ cột của price_matrix tại row 0, giữ `hold_days` phiên.

    Args:
        hold_days: số phiên giữ (positional offset). None = giữ tới hết matrix.
        commission_bps: phí round-trip (bps). Áp như haircut vốn khi vào lệnh.

    Returns:
        BasketResult (equity curve, per-ticker return, stats).
    """
    empty = BasketResult(
        equity_curve=pd.Series(dtype=float), per_ticker_return=pd.Series(dtype=float),
        n_assets=0, n_dropped=0, start_date=None, end_date=None,
        realized_horizon=0, engine="pandas", stats=_metrics._empty_metrics(),
    )
    if price_matrix is None or price_matrix.empty:
        return empty

    n_rows = len(price_matrix)
    max_hold = n_rows - 1
    hold = max_hold if hold_days is None else min(hold_days, max_hold)
    if hold < 1:
        return empty

    sub = price_matrix.iloc[0: hold + 1].copy()

    # Loại cột: (1) thiếu giá baseline as-of → không mua được;
    #           (2) có baseline nhưng KHÔNG có quan sát forward nào trong [1..hold]
    #               (mã ngừng GD ngay sau as-of) → không có holding-period return thật,
    #               không để ffill biến thành return 0% giả.
    baseline = sub.iloc[0]
    has_baseline = baseline.notna()
    has_forward = sub.iloc[1: hold + 1].notna().any(axis=0)
    valid = has_baseline & has_forward
    n_dropped = int((~valid).sum())
    sub = sub.loc[:, valid]
    n_assets = sub.shape[1]
    if n_assets == 0:
        empty.n_dropped = n_dropped
        return empty

    baseline = sub.iloc[0].astype(float)
    # ffill giá cho mã delisted giữa kỳ (giữ giá cuối = coi như đóng băng vị thế)
    sub_ffill = sub.ffill()
    end_price = sub_ffill.iloc[hold].astype(float)
    per_ticker_return = (end_price / baseline - 1.0) * 100.0

    fee = commission_bps / 1e4
    start_date = sub.index[0].date()
    end_date = sub.index[hold].date()

    # ── Engine chính: vectorbt ────────────────────────────────
    equity_curve, stats, engine = _simulate_vbt(
        sub_ffill, initial_capital, fee, risk_free_rate,
    )
    if equity_curve is None:
        # ── Fallback: pandas thuần ────────────────────────────
        norm = sub_ffill.div(baseline, axis=1)          # p_t / p_0 mỗi cột
        deployed = initial_capital * (1.0 - fee)
        equity_curve = deployed * norm.mean(axis=1, skipna=True)
        equity_curve.index = sub_ffill.index
        stats = _metrics.compute_metrics(
            equity_curve, risk_free_rate=risk_free_rate,
        )
        engine = "pandas"

    return BasketResult(
        equity_curve=equity_curve,
        per_ticker_return=per_ticker_return,
        n_assets=n_assets,
        n_dropped=n_dropped,
        start_date=start_date,
        end_date=end_date,
        realized_horizon=hold,
        engine=engine,
        stats=stats,
    )


def _simulate_vbt(
    close: pd.DataFrame,
    initial_capital: float,
    fee: float,
    risk_free_rate: float,
):
    """
    Chạy vbt.Portfolio.from_orders equal-weight buy-and-hold.
    Trả (equity_curve, stats, 'vectorbt') hoặc (None, None, None) nếu lỗi.
    """
    try:
        import vectorbt as vbt  # noqa: PLC0415

        n = close.shape[1]
        # Đặt target 1/n tại row 0, NaN các row sau = không rebalance (giữ nguyên)
        size = pd.DataFrame(np.nan, index=close.index, columns=close.columns)
        size.iloc[0] = 1.0 / n

        pf = vbt.Portfolio.from_orders(
            close=close,
            size=size,
            size_type="targetpercent",
            group_by=True,
            cash_sharing=True,
            init_cash=float(initial_capital),
            fees=float(fee),
            freq="1D",
        )
        equity = pf.value()
        if isinstance(equity, pd.DataFrame):
            equity = equity.iloc[:, 0]
        equity = pd.Series(equity.values, index=close.index, name="equity").astype(float)

        stats = _stats_from_vbt(pf, equity, risk_free_rate)
        return equity, stats, "vectorbt"
    except Exception as exc:   # noqa: BLE001
        logger.debug(f"[engine] vectorbt path lỗi ({exc}); fallback pandas")
        return None, None, None


def _stats_from_vbt(pf, equity: pd.Series, risk_free_rate: float) -> dict:
    """
    Lấy metric từ pf.stats(); bổ sung/đồng bộ bằng compute_metrics để đảm bảo
    đủ key mà report cần (một số key vbt đặt tên khác nhau theo version).
    """
    base = _metrics.compute_metrics(equity, risk_free_rate=risk_free_rate)
    try:
        s = pf.stats()

        def _get(*names):
            for nm in names:
                if nm in s.index:
                    val = s[nm]
                    return float(val) if pd.notna(val) else None
            return None

        vbt_total = _get("Total Return [%]")
        vbt_sharpe = _get("Sharpe Ratio")
        vbt_sortino = _get("Sortino Ratio")
        vbt_maxdd = _get("Max Drawdown [%]")
        if vbt_total is not None:
            base["total_return"] = vbt_total
        if vbt_sharpe is not None:
            base["sharpe"] = vbt_sharpe
        if vbt_sortino is not None:
            base["sortino"] = vbt_sortino
        if vbt_maxdd is not None:
            base["max_drawdown"] = -abs(vbt_maxdd)   # vbt trả dương, quy ước ta là âm
        base["vbt_raw"] = {k: (float(v) if isinstance(v, (int, float)) and pd.notna(v) else str(v))
                           for k, v in s.to_dict().items()}
    except Exception as exc:   # noqa: BLE001
        logger.debug(f"[engine] pf.stats() lỗi ({exc}); dùng compute_metrics")
    return base

"""
Migration một lần: gắn hậu tố `.US` cho mọi ticker market=US (AAPL → AAPL.US).

Lý do: `symbol.ticker` là khoá duy nhất toàn hệ thống, mã VN để trần → mã US trần đè
lên mã VN cùng tên (CAT, ABT, ... 49 mã S&P 500). Xem TICKER_SUFFIX trong constants.

Đổi `symbol` + `symbol.benchmark` + `market_config.benchmark` + các bảng nhỏ có cột
`ticker`. Riêng 3 bảng DẪN XUẤT (`price_daily`, `indicator_daily`, `signal_daily`) thì
XOÁ dòng US chứ không đổi tên: UPDATE/INSERT hàng triệu dòng vào bảng có unique index
+ FK trên DuckDB mất >17 phút/bảng (đo 2026-10-11), trong khi nạp lại từ Yahoo ~10 phút.

⇒ SAU KHI CHẠY PHẢI NẠP LẠI:  tools/run_global_pipeline.sh US

Idempotent: mã đã có `.US` thì bỏ qua; chạy lại sau khi đứt giữa chừng là an toàn.
Hai transaction (DuckDB không cho xoá symbol cha trong CÙNG transaction vừa đổi FK
của bảng con). BACKUP DB TRƯỚC KHI CHẠY.

Usage:
    python scripts/migrate_us_ticker_suffix.py --dry-run
    python scripts/migrate_us_ticker_suffix.py
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.constants import US_TICKER_SUFFIX, Market
from app.core.logging import logger
from app.storage.database import db_session

# Bảng suy ra lại được từ Yahoo / pipeline → xoá rồi nạp lại, không đổi tên tại chỗ.
_REBUILD_TABLES = ("price_daily", "indicator_daily", "signal_daily")

_OLD = "SELECT ticker FROM symbol WHERE market = ? AND NOT ends_with(ticker, ?)"


def run(dry_run: bool = False) -> int:
    params = [Market.US.value, US_TICKER_SUFFIX]
    with db_session() as conn:
        n_old = conn.execute(f"SELECT count(*) FROM ({_OLD})", params).fetchone()[0]
        child_tables = [
            r[0] for r in conn.execute(
                "SELECT table_name FROM information_schema.columns "
                "WHERE column_name = 'ticker' AND table_name <> 'symbol' ORDER BY 1"
            ).fetchall()
        ]
        before = {
            t: conn.execute(
                f"SELECT count(*) FROM {t} WHERE ticker IN ({_OLD})", params
            ).fetchone()[0]
            for t in child_tables
        }
        logger.info(f"[migrate] {n_old} mã US chưa có hậu tố; dòng cần đổi: {before}")
        if n_old == 0 or dry_run:
            return 0

        conn.execute("BEGIN")
        try:
            # 1. Symbol mới (FK: phải có trước khi đổi bảng con)
            conn.execute(
                f"""
                INSERT INTO symbol (ticker, market, name, sector, benchmark, active, created_at)
                SELECT ticker || ?, market, name, sector, benchmark, active, created_at
                FROM symbol WHERE ticker IN ({_OLD})
                ON CONFLICT (ticker) DO NOTHING
                """,
                [US_TICKER_SUFFIX, *params],
            )
            # 2. Bảng con: bảng dẫn xuất thì xoá, bảng nhỏ thì đổi tên
            for t in child_tables:
                if t in _REBUILD_TABLES:
                    conn.execute(f"DELETE FROM {t} WHERE ticker IN ({_OLD})", params)
                else:
                    conn.execute(
                        f"UPDATE {t} SET ticker = ticker || ? WHERE ticker IN ({_OLD})",
                        [US_TICKER_SUFFIX, *params],
                    )
            after = {
                t: conn.execute(
                    f"SELECT count(*) FROM {t} t JOIN symbol s USING (ticker) "
                    "WHERE s.market = ? AND ends_with(t.ticker, ?)", params
                ).fetchone()[0]
                for t in child_tables
            }
            # after đếm cả mã đã migrate từ lần trước → chỉ được >= before
            lost = {
                t: (before[t], after[t]) for t in child_tables
                if t not in _REBUILD_TABLES and after[t] < before[t]
            }
            if lost:
                raise RuntimeError(f"mất dòng sau migrate (trước, sau): {lost}")
            conn.execute("COMMIT")

            conn.execute("BEGIN")
            # 3. Symbol cũ (giờ không còn bảng con nào trỏ tới)
            conn.execute(
                "DELETE FROM symbol WHERE market = ? AND NOT ends_with(ticker, ?)", params
            )
            # 4. Benchmark trỏ về ticker mới
            conn.execute(
                "UPDATE symbol SET benchmark = benchmark || ? "
                "WHERE market = ? AND benchmark IS NOT NULL AND NOT ends_with(benchmark, ?)",
                [US_TICKER_SUFFIX, *params],
            )
            conn.execute(
                "UPDATE market_config SET benchmark = benchmark || ? "
                "WHERE market = ? AND NOT ends_with(benchmark, ?)",
                [US_TICKER_SUFFIX, *params],
            )
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            logger.exception("[migrate] lỗi — đã rollback transaction đang chạy; chạy lại script để làm tiếp")
            return 1

        logger.info(f"[migrate] xong {n_old} mã; dòng market=US sau migrate: {after}")
        logger.warning(
            f"[migrate] đã XOÁ dòng US ở {', '.join(_REBUILD_TABLES)} — "
            "nạp lại: tools/run_global_pipeline.sh US"
        )
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true", default=False)
    sys.exit(run(dry_run=parser.parse_args().dry_run))

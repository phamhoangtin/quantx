"""
Chuẩn hoá kết quả trả về của `pandas-ta`.

Vì sao cần: khi chuỗi giá ngắn hơn lookback (mã mới list <200 phiên gặp
`ta.ema(close, length=200)`), pandas-ta trả **`None`** chứ không phải Series NaN.
Gán thẳng `None` vào DataFrame tạo ra cột dtype=object toàn `None`, và mọi phép
so sánh sau đó vỡ:

    TypeError: '>' not supported between instances of 'float' and 'NoneType'

Với hàm trả DataFrame (macd/stoch/bbands/adx) thì `None.columns` ném AttributeError.

Cách xử lý: quy về Series NaN — "chỉ báo chưa xác định" là trạng thái hợp lệ, để
`.where(...notna())` phía sau tự sinh `pd.NA` cho các state flag như mọi hàng warmup
khác. KHÔNG bịa số 0 (0 là một giá trị có nghĩa với MACD hist, CCI, OBV).
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def nan_series(index: pd.Index) -> pd.Series:
    """Series NaN float khớp index của df gốc."""
    return pd.Series(np.nan, index=index, dtype="float64")


def safe_series(result: pd.Series | None, index: pd.Index) -> pd.Series:
    """Kết quả 1 cột của pandas-ta (ema/sma/rsi/atr/cci/obv/mfi...)."""
    if result is None:
        return nan_series(index)
    return result


def safe_column(frame: pd.DataFrame | None, prefix: str, index: pd.Index) -> pd.Series:
    """
    Bóc một cột theo prefix từ frame nhiều cột của pandas-ta.

    Trả NaN series nếu frame là None (chuỗi quá ngắn) hoặc không có cột nào khớp
    prefix (pandas-ta đổi tên cột giữa các version).
    """
    if frame is None:
        return nan_series(index)
    column = next((name for name in frame.columns if name.startswith(prefix)), None)
    if column is None:
        return nan_series(index)
    return frame[column]

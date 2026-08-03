# Volatility 60d

Độ lệch chuẩn (annualized) của lợi suất hàng ngày trong 60 phiên gần nhất — thước đo mức độ
dao động giá, không phải hướng.

Đây là một hard filter, không phải thành phần điểm: mã có `volatility_60d > 80%` bị loại
thẳng khỏi danh sách BUY/WATCH, không được chấm điểm. Với danh mục thiên về defensive, biến
động thấp là một tiêu chí ưu tiên.

Không nhầm với `atr_pct` (biến động trong ngày, đo bằng ATR) — đây là biến động của lợi suất
đóng cửa qua thời gian.

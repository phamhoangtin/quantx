# RSI (14)

Đo tốc độ và biên độ dao động giá trong 14 phiên gần nhất, thang điểm 0–100. Dưới 30
thường được coi là vùng quá bán, trên 70 là quá mua.

StockLens dùng vùng **40–60** làm tín hiệu pullback trong swing score: mã còn nằm trong
xu hướng nhưng vừa nghỉ ngơi, không phải bắt đáy ở vùng quá bán sâu.

Tính trên `adj_close` (giá đã điều chỉnh cổ tức), không phải giá đóng cửa thô.

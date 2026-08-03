# MACD histogram

Histogram = đường MACD (EMA12 − EMA26) trừ đường tín hiệu (EMA9 của MACD). Dương nghĩa là
động lượng ngắn hạn đang nghiêng về phía mua, âm là nghiêng về phía bán.

StockLens tách hai khái niệm khác nhau trên cùng cột này:

- **Event** (`macd_hist_cross_positive`): histogram vừa đổi dấu từ âm sang dương ngay phiên
  này — đây là tín hiệu mới, được cộng điểm swing.
- **State** (giá trị histogram hiện tại): chỉ nói động lượng đã dương hay âm từ trước, không
  phải một sự kiện mới.

Không có event trong phiên không có nghĩa là điểm yếu — chỉ là chưa có cú cắt nào xảy ra.

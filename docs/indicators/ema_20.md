# EMA 20

Trung bình động luỹ thừa (exponential moving average) 20 phiên, đại diện xu hướng ngắn hạn.
So với trung bình cộng thường, EMA phản ứng nhanh hơn với biến động giá gần đây.

Giá đóng cửa nằm trên EMA20 nghĩa là phe mua đang kiểm soát khung thời gian swing (1–4
tuần). StockLens dùng điều kiện `close > ema_20` làm một trong bốn thành phần swing score.

Tính trên `adj_close`, không phải giá đóng cửa thô — quan trọng với cổ phiếu VN vì chia cổ
tức liên tục.

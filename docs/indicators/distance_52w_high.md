# Khoảng cách tới đỉnh 52 tuần

Chênh lệch % giữa giá hiện tại và giá cao nhất 252 phiên (52 tuần) gần nhất. 0% nghĩa là
đang ở đỉnh; càng âm nghĩa là càng xa đỉnh.

Xuất hiện trong một hard filter kết hợp: mã bị loại nếu vừa `distance_52w_high < -40%` VÀ
`close < ema_200` cùng lúc — xa đỉnh một mình chưa đủ để loại nếu xu hướng dài hạn vẫn còn
nguyên (giá vẫn trên EMA200).

Đơn vị và cách đọc tương tự `current_drawdown`, nhưng mốc so sánh là đỉnh 52 tuần thay vì
"đỉnh gần nhất" nói chung.

# Current drawdown

Khoảng cách từ giá hiện tại xuống đỉnh cao nhất 252 phiên (52 tuần) gần nhất, tính theo %.
Luôn ≤ 0 — càng âm nghĩa là giá càng xa đỉnh.

Là một phần của hard filter: `current_drawdown < -50%` bị loại thẳng khỏi BUY/WATCH, bất kể
điểm kỹ thuật khác tốt thế nào — rủi ro hồi phục ở mức drawdown sâu này quá lớn để đưa vào
danh sách theo dõi chủ động.

Khác với `max_drawdown_252d` (drawdown SÂU NHẤT từng chạm trong 252 phiên) — cột này là
drawdown tại thời điểm hiện tại.

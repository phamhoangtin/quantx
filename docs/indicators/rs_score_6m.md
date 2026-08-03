# RS score 6 tháng

Lợi suất 126 phiên (≈6 tháng) của mã trừ đi lợi suất cùng kỳ của benchmark thị trường
(VNINDEX cho VN). Dương nghĩa là dòng tiền đang ưu tiên mã này hơn thị trường chung.

Một mã tăng 10% trong khi index tăng 15% vẫn là **yếu thật** — RS score sẽ âm dù giá tuyệt
đối vẫn đi lên. Đây là lý do dùng RS tương đối thay vì chỉ nhìn lợi suất tuyệt đối.

StockLens dùng `rs_score_6m > 0` làm điều kiện "RS positive" (variant income, VN) hoặc kết
hợp với `rs_rank_6m ≥ 70` cho điều kiện "RS strong" (variant growth, US/HK/SG/JP).

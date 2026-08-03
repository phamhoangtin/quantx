# Giá trị giao dịch bình quân 20 phiên

Trung bình `close × volume` trong 20 phiên gần nhất — quy mô dòng tiền thực sự chảy qua mã
mỗi ngày, không phải khối lượng cổ phiếu đơn thuần.

Đây là một hard filter, không phải thành phần điểm: dưới ngưỡng thanh khoản của thị trường
(VN: 2 tỷ VND/ngày) thì một lệnh vài trăm triệu đã tự làm trượt giá, và mọi tín hiệu kỹ
thuật trở nên khó thực thi trên thực tế.

Ngưỡng khác nhau theo từng thị trường (`market_config.liquidity_threshold`), vì quy mô thị
trường US/HK/SG/JP khác VN.

# Mộc POS - Mini POS

Website quản lý bán hàng và tính hóa đơn cho quán trà sữa,
cà phê, bánh ngọt và đồ ăn nhẹ.

## Cấu trúc dự án

commercial-pos/
- app.py
- requirements.txt
- README.md

## Công nghệ

- Python
- Streamlit
- SQLite
- Pandas
- ReportLab

## Cài đặt

Cài Python trên máy tính.

Mở Terminal tại thư mục dự án và chạy:

pip install -r requirements.txt

## Khởi chạy

streamlit run app.py

Sau khi chạy, mở trình duyệt tại:

http://localhost:8501

## Chức năng

- Quản lý sản phẩm.
- Quản lý topping.
- Tùy chỉnh size, đường, đá.
- Thêm ghi chú cho từng món.
- Quản lý giỏ hàng.
- Tính tiền tự động.
- Giảm giá và phụ thu.
- VAT tùy chọn.
- Tính tiền khách đưa và tiền thừa.
- Tạo mã hóa đơn tự động.
- Lưu hóa đơn bằng SQLite.
- Xuất hóa đơn PDF.
- Tra cứu lịch sử hóa đơn.
- Báo cáo doanh thu từ dữ liệu thực tế.

## Database

Ứng dụng tự tạo database SQLite có tên:

pos.db

Database lưu sản phẩm, topping và hóa đơn.

Không xóa file pos.db nếu muốn giữ dữ liệu bán hàng.

## Lưu ý triển khai online

Nếu triển khai trên nền tảng cloud, cần sử dụng ổ lưu trữ
bền vững hoặc chuyển sang PostgreSQL.

Không nên dùng file SQLite trên filesystem tạm thời
làm nơi lưu dữ liệu kinh doanh lâu dài.# App-tinh-tien-quan-tra-sua

# Daily FX ETL & Comparison Pipeline

Dự án pipeline ETL (Extract - Transform - Load) tự động thu thập tỷ giá ngoại tệ hàng ngày (USD sang VND, EUR, JPY, GBP...) từ API mở, lưu trữ vào SQLite với cơ chế chống trùng lặp (Idempotency), và cung cấp câu lệnh so sánh tỷ giá hôm nay so với tuần trước.

---

## 📌 Dự án làm về gì?

- **Thu thập tỷ giá (Extract)**: Lấy dữ liệu tỷ giá hàng ngày từ API miễn phí.
- **Lưu trữ dữ liệu (Load)**: Thiết kế bảng SQLite đơn giản, áp dụng tính bất biến (**Idempotency**) để đảm bảo dù chạy script nhiều lần trong ngày vẫn chỉ lưu một bản ghi duy nhất cho mỗi đồng tiền.
- **Báo cáo & Phân tích (Report)**: Cung cấp câu lệnh so sánh biến động tỷ giá giữa hôm nay và 7 ngày trước.
- **Tự động hóa**: Hỗ trợ lập lịch chạy định kỳ mỗi ngày (Cron / Windows Task Scheduler / GitHub Actions).

---

## 🛠️ Yêu cầu môi trường

- **Python**: Phiên bản 3.10 trở lên.
- **Thư viện**: Sử dụng hoàn toàn thư viện tiêu chuẩn của Python (**Zero-External-Dependencies**):
  - `sqlite3`: Quản lý cơ sở dữ liệu.
  - `urllib`: Gọi API qua HTTP.
  - `argparse`: Giao diện dòng lệnh (CLI).
  - `unittest`: Kiểm thử tự động.
- Không yêu cầu cài đặt thêm bất kỳ gói bên ngoài nào qua `pip`.

---

## 🚀 Cách sử dụng repo

### 1. Tải repository về máy
```bash
git clone <repo-url>
cd daily-fx-etl
```

### 2. Kiểm tra phiên bản Python
```bash
python --version   # hoặc python3 --version
```

### 3. Cấu trúc thư mục cơ bản
```
daily-fx-etl/
├── data/              # Chứa file SQLite database (fx_rates.db)
├── logs/              # Chứa file nhật ký hoạt động
├── fx_etl/            # Mã nguồn chính của pipeline
├── tests/             # Bộ kiểm thử tự động
├── scripts/           # Kịch bản lập lịch chạy tự động
├── README.md          # Tài liệu dự án
└── SPEC.md            # Đặc tả kỹ thuật chi tiết
```

---

*(Các hướng dẫn chi tiết về lệnh CLI, kết quả mẫu và cấu hình lập lịch sẽ được hoàn thiện và bổ sung dần trong quá trình phát triển).*

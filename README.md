# Daily FX ETL & Comparison Pipeline

Dự án pipeline ETL (Extract - Transform - Load) tự động thu thập tỷ giá ngoại tệ hàng ngày (USD sang VND, EUR, JPY, GBP...) từ API mở, lưu trữ vào SQLite với cơ chế chống trùng lặp (**Idempotency**), và cung cấp câu lệnh so sánh tỷ giá hôm nay so với tuần trước.

---

## 📌 Dự án làm về gì?

- **Thu thập tỷ giá (Extract)**: Lấy dữ liệu tỷ giá hàng ngày từ API mở `open.er-api.com` với cơ chế retry tự động (exponential backoff) khi mạng lỗi hoặc timeout.
- **Lưu trữ dữ liệu (Load & Idempotency)**: Thiết kế bảng SQLite với khóa chính kết hợp `(rate_date, base_currency, target_currency)`. Chạy script nhiều lần trong cùng một ngày vẫn duy trì đúng một bản ghi cho mỗi đồng tiền mà không bị nhân đôi.
- **Báo cáo & Phân tích (Report)**: Cung cấp câu lệnh so sánh biến động tỷ giá giữa hôm nay và 7 ngày trước (có cơ chế tự động fallback về ngày giao dịch gần nhất nếu 7 ngày trước rơi vào ngày nghỉ cuối tuần).
- **Tự động hóa**: Hỗ trợ lập lịch chạy định kỳ mỗi ngày bằng Cron (Linux/macOS), Windows Task Scheduler, hoặc GitHub Actions.

---

## 🛠️ Yêu cầu môi trường

- **Python**: Phiên bản 3.10 trở lên.
- **Triết lý Zero-External-Dependencies**: Sử dụng hoàn toàn thư viện tiêu chuẩn của Python:
  - `sqlite3`: Quản lý cơ sở dữ liệu cục bộ.
  - `urllib.request`: Gọi API qua HTTP với timeout và retry.
  - `argparse`: Giao diện dòng lệnh (CLI).
  - `unittest`: Bộ kiểm thử tự động toàn diện.
  - `logging`: Ghi log ra màn hình và file `logs/fx_etl.log`.
- **Không cần cài đặt `pip install`**.

---

## 🚀 Hướng dẫn sử dụng CLI

### 1. Thu thập tỷ giá (`fetch`)
Mặc định lấy tỷ giá gốc `USD` sang các đồng tiền `VND`, `EUR`, `JPY`, `GBP`:
```bash
python3 -m fx_etl.cli fetch
```

Tùy chỉnh đồng tiền gốc và danh sách đồng tiền đích:
```bash
python3 -m fx_etl.cli fetch --base USD --targets VND,EUR,JPY,GBP,SGD,CAD
```

> **Tính bất biến (Idempotency)**: Chạy nhiều lần trong cùng một ngày chỉ cập nhật tỷ giá và thời điểm lấy (`fetched_at`), không làm tăng số dòng dữ liệu trong database.

### 2. Kiểm tra trạng thái dữ liệu trong ngày (`status`)
Kiểm tra xem ngày hôm nay đã có dữ liệu tỷ giá hay chưa:
```bash
python3 -m fx_etl.cli status
```

### 3. Xem báo cáo so sánh tỷ giá so với tuần trước (`report`)
So sánh tỷ giá hôm nay với 7 ngày trước:
```bash
python3 -m fx_etl.cli report --base USD --days 7
```

*Ví dụ kết quả hiển thị trên Terminal:*
```
========================================================================================
 BÁO CÁO BIẾN ĐỘNG TỶ GIÁ NGOẠI TỆ (Base: USD)
 Hôm nay: 2026-11-28  |  Quá khứ: 2026-11-21 (đúng 7 ngày trước)
========================================================================================
Mã NT    Hôm nay            Quá khứ            Chênh lệch         Biến động (%)  
----------------------------------------------------------------------------------------
VND      25,839.82          25,780.00          +59.82             ▲ +0.23%       
EUR      0.9136             0.9200             -0.0064            ▼ -0.69%       
JPY      159.52             158.00             +1.52              ▲ +0.96%       
GBP      0.7630             0.7630             0.0000             ▲ +0.01%       
========================================================================================
```

---

## 🧪 Chạy kiểm thử tự động (Unit Tests)

Bộ kiểm thử bao gồm đầy đủ mock API (kiểm tra timeout, retry, HTTP error), kiểm tra tính bất biến SQLite, và thuật toán so sánh ngày nghỉ.

Chạy toàn bộ 12 test cases:
```bash
python3 -m unittest discover -s tests -p "test_*.py" -v
```

---

## ⏰ Hướng dẫn lập lịch chạy tự động (Scheduling)

### 1. Cron trên Linux / macOS / WSL
Thêm lệnh chạy định kỳ mỗi sáng lúc 07:00 vào crontab:
```bash
crontab -e
```
Thêm dòng:
```bash
0 7 * * * cd /duong/dan/den/daily-fx-etl && python3 -m fx_etl.cli fetch >> logs/cron.log 2>&1
```
*(Hoặc sử dụng script có sẵn tại [scripts/cron_job.sh](file:///scripts/cron_job.sh))*

### 2. Windows Task Scheduler
Xem hướng dẫn tạo task chạy 07:00 AM mỗi ngày bằng PowerShell tại [scripts/task_scheduler.ps1](file:///scripts/task_scheduler.ps1).

### 3. GitHub Actions (Chạy miễn phí trên Cloud)
Dự án đã tích hợp sẵn workflow tại [.github/workflows/daily_fx.yml](file:///.github/workflows/daily_fx.yml) tự động kích hoạt mỗi ngày một lần vào 01:00 UTC (08:00 AM giờ Việt Nam).

---

## 📁 Cấu trúc thư mục dự án

```
daily-fx-etl/
├── data/
│   └── fx_rates.db            # Cơ sở dữ liệu SQLite lưu tỷ giá
├── logs/
│   └── fx_etl.log             # Nhật ký hoạt động chi tiết
├── fx_etl/
│   ├── __init__.py            # Khai báo package & phiên bản
│   ├── api.py                 # Gọi API tỷ giá với timeout & retry exponential backoff
│   ├── db.py                  # Khởi tạo schema SQLite, kết nối & idempotent upsert
│   ├── service.py             # Điều phối pipeline ETL & thuật toán so sánh tỷ giá
│   └── cli.py                 # CLI entrypoint: fetch, status, report
├── tests/
│   ├── __init__.py
│   ├── test_api.py            # Unit test API: mock HTTP, timeout, retry 3 lần
│   ├── test_db.py             # Unit test DB: kiểm tra schema & tính bất biến (idempotency)
│   └── test_service.py        # Unit test Service: so sánh tỷ giá & fallback ngày nghỉ
├── scripts/
│   ├── cron_job.sh            # Script chạy tự động cho Linux/macOS
│   └── task_scheduler.ps1     # Script tạo Task Scheduler cho Windows
├── .github/
│   └── workflows/
│       └── daily_fx.yml       # Workflow tự động chạy trên GitHub Actions
├── tasks/
│   ├── plan.md                # Kế hoạch kỹ thuật
│   └── todo.md                # Danh sách công việc nghiệm thu
├── .gitignore
├── README.md                  # Hướng dẫn sử dụng
└── SPEC.md                    # Tài liệu đặc tả kỹ thuật
```

# Technical Implementation Plan: Daily FX ETL

## Overview
Xây dựng pipeline ETL hoàn chỉnh cho tỷ giá ngoại tệ, đảm bảo tính bất biến (idempotency), xử lý lỗi mạng bền bỉ (resilient API client with retry), phân tích so sánh tỷ giá hôm nay vs 7 ngày trước, và giao diện dòng lệnh (CLI).

---

## 1. Components & Dependency Order

```mermaid
graph TD
    A[fx_etl/db.py - SQLite & Idempotency] --> C[fx_etl/service.py - Orchestrator & Analytics]
    B[fx_etl/api.py - HTTP Client & Retry] --> C
    C --> D[fx_etl/cli.py - Command Line Interface]
```

### Thứ tự triển khai:
1. **Database Layer (`fx_etl/db.py`)**:
   - Nền tảng lưu trữ, độc lập không phụ thuộc module nào.
   - Cung cấp schema, `init_db`, `save_rates` (idempotent upsert), và các hàm truy vấn tỷ giá theo ngày / tìm ngày gần nhất.
2. **API Client Layer (`fx_etl/api.py`)**:
   - Độc lập với DB.
   - Gọi API `open.er-api.com` sử dụng `urllib.request`, retry với exponential backoff, xử lý timeout và lỗi mạng.
3. **Service Layer (`fx_etl/service.py`)**:
   - Kết nối `api.py` và `db.py`.
   - Thực thi pipeline: Lấy dữ liệu -> Lọc ngoại tệ -> Lưu vào DB.
   - Thực hiện logic so sánh: Lấy tỷ giá hôm nay vs $T-7$ ngày (với thuật toán fallback ngày gần nhất).
   - Kiểm tra trạng thái dữ liệu trong ngày.
4. **CLI Entrypoint (`fx_etl/cli.py`)**:
   - Cung cấp giao diện dòng lệnh với các lệnh: `fetch`, `status`, `report`.
   - Định dạng bảng báo cáo đẹp mắt, căn chỉnh lề chuẩn.

---

## 2. Rủi ro & Chiến lược giảm thiểu (Risks & Mitigations)
- **Rủi ro 1: Thị trường tài chính đóng cửa cuối tuần / ngày lễ**:
  - *Giải pháp*: Khi so sánh với 7 ngày trước, nếu ngày $T-7$ không có dữ liệu, tự động tìm ngày có dữ liệu gần nhất trong khoảng 14 ngày trước đó và chú thích rõ ngày so sánh trên bảng báo cáo.
- **Rủi ro 2: Chạy lặp lại trong ngày làm sai lệch dữ liệu**:
  - *Giải pháp*: Khóa chính tổng hợp `(rate_date, base_currency, target_currency)` cùng cú pháp `INSERT INTO ... ON CONFLICT DO UPDATE` (hoặc `INSERT OR REPLACE`) bảo đảm idempotency 100%.
- **Rủi ro 3: Lỗi mạng chập chờn hoặc API giới hạn rate limit**:
  - *Giải pháp*: Thiết lập `timeout=10s`, retry tối đa 3 lần với exponential backoff (`sleep = 1.5 ^ (attempt - 1)`).

---

## 3. Điểm kiểm tra chất lượng (Verification Checkpoints)
- **Checkpoint 1**: Chạy `test_db.py` kiểm tra schema và idempotency thành công.
- **Checkpoint 2**: Chạy `test_api.py` kiểm tra giả lập mạng, retry và parse JSON thành công.
- **Checkpoint 3**: Chạy `test_service.py` kiểm tra logic so sánh tỷ giá và fallback thành công.
- **Checkpoint 4**: Chạy trực tiếp các lệnh CLI `python -m fx_etl.cli fetch`, `status`, `report` trên môi trường thực tế.

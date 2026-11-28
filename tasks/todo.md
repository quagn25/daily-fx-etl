# Task Breakdown: Daily FX ETL

- [x] Task 1: Xây dựng Database Layer & Kiểm thử tính Idempotency
  - Acceptance: Schema `fx_rates` được tạo đúng cấu trúc; hàm `save_rates` thực hiện idempotent upsert; truy vấn tỷ giá theo ngày và tìm ngày gần nhất hoạt động chính xác.
  - Verify: Chạy `python -m unittest tests/test_db.py` vượt qua toàn bộ test cases.
  - Files: `fx_etl/db.py`, `tests/test_db.py`

- [x] Task 2: Xây dựng API Client có Retry & Exponential Backoff
  - Acceptance: Hàm `fetch_exchange_rates` lấy dữ liệu từ API; tự động thử lại khi gặp lỗi mạng/timeout; bắn ra ngoại lệ rõ ràng khi vượt quá số lần retry.
  - Verify: Chạy `python -m unittest tests/test_api.py` vượt qua toàn bộ mock tests.
  - Files: `fx_etl/api.py`, `tests/test_api.py`

- [x] Task 3: Xây dựng Service Layer (ETL Orchestrator & Comparison Logic)
  - Acceptance: Hàm `run_fetch_pipeline` kết nối API và DB; hàm `compare_rates` tính toán chênh lệch $\Delta$ và $\%$, xử lý fallback ngày nghỉ; hàm `get_status` trả về trạng thái dữ liệu hôm nay.
  - Verify: Chạy `python -m unittest tests/test_service.py` vượt qua toàn bộ test cases.
  - Files: `fx_etl/service.py`, `tests/test_service.py`

- [x] Task 4: Xây dựng CLI Entrypoint & Báo cáo Terminal
  - Acceptance: Hỗ trợ 3 subcommand `fetch`, `status`, `report` qua `argparse`; định dạng bảng so sánh dễ đọc với ký hiệu biến động `▲`, `▼`, `=`.
  - Verify: Chạy thực tế `python -m fx_etl.cli fetch`, `python -m fx_etl.cli status`, `python -m fx_etl.cli report`.
  - Files: `fx_etl/cli.py`

- [x] Task 5: Chạy toàn bộ Test Suite & Cập nhật README hoàn chỉnh
  - Acceptance: Tất cả unit test `tests/test_*.py` đều pass 100%; README cập nhật hướng dẫn CLI thực tế.
  - Verify: `python -m unittest discover -s tests -p "test_*.py" -v`
  - Files: `README.md`

# Spec: Daily FX ETL Pipeline & Comparison Reporter

## Objective
Xây dựng một pipeline ETL (Extract - Transform - Load) nhỏ gọn, đáng tin cậy để:
1. **Extract**: Lấy tỷ giá ngoại tệ hàng ngày (mặc định đồng gốc `USD` sang các đồng tiền đích như `VND`, `EUR`, `JPY`, `GBP`) từ API tỷ giá mở, miễn phí và không cần API key (`https://open.er-api.com/v6/latest/USD`).
2. **Transform & Load**: Lưu vào cơ sở dữ liệu SQLite cục bộ đảm bảo **tính bất biến (Idempotency)** — chạy nhiều lần trong cùng một ngày không bị nhân đôi dòng dữ liệu nhờ khóa duy nhất `(rate_date, base_currency, target_currency)` và `INSERT OR REPLACE`.
3. **Analyze & Report**: Cung cấp giao diện dòng lệnh (CLI) hiển thị bảng tỷ giá hôm nay so với 7 ngày trước (phần trăm thay đổi `+X.XX%`, chênh lệch tuyệt đối, có xử lý fallback khi 7 ngày trước rơi vào ngày nghỉ hoặc chưa có dữ liệu).
4. **Automate & Monitor**: Hỗ trợ ghi log chi tiết (thành công/thất bại, thời gian chạy, số bản ghi), kiểm tra trạng thái dữ liệu trong ngày và cung cấp sẵn script lập lịch tự động (Cron / Windows Task Scheduler / GitHub Actions).

Đối tượng sử dụng: Lập trình viên muốn theo dõi tỷ giá thực tế, học hỏi mô hình ETL chuẩn mực và ứng dụng thực tế về xử lý lỗi mạng, idempotency cơ sở dữ liệu và tự động hóa tác vụ.

---

## Tech Stack
- **Ngôn ngữ**: Python 3.10+
- **Thư viện chính**:
  - Tiêu chuẩn (Standard Library): `sqlite3` (lưu trữ), `urllib.request` / `urllib.error` (HTTP client), `json` (parse API), `argparse` (CLI), `logging` (ghi nhật ký), `datetime` (xử lý ngày giờ), `unittest` (kiểm thử tự động).
  - *Ghi chú thiết kế*: Pipeline ưu tiên **Zero-External-Dependencies** (chỉ dùng Python Standard Library) để có thể chạy ngay trên bất kỳ máy nào (Windows/Linux/WSL) mà không bắt buộc cài đặt package ngoài. Đồng thời vẫn hỗ trợ chạy với `pytest` nếu môi trường có sẵn.
- **Cơ sở dữ liệu**: SQLite 3 (lưu tại file `data/fx_rates.db`).

---

## Commands
Tất cả các lệnh có thể chạy trực tiếp từ thư mục gốc của dự án:

- **Chạy ETL lấy tỷ giá hôm nay (mặc định USD -> VND, EUR, JPY, GBP)**:
  ```bash
  python -m fx_etl.cli fetch
  ```
- **Chạy ETL với tham số tùy chỉnh (đồng gốc và danh sách đích)**:
  ```bash
  python -m fx_etl.cli fetch --base USD --targets VND,EUR,JPY,GBP,SGD,CAD
  ```
- **Kiểm tra trạng thái dữ liệu hôm nay (đã cào chưa, lúc mấy giờ)**:
  ```bash
  python -m fx_etl.cli status
  ```
- **Xem báo cáo so sánh tỷ giá hôm nay với 7 ngày trước**:
  ```bash
  python -m fx_etl.cli report --base USD --days 7
  ```
- **Chạy bộ kiểm thử tự động (Unit & Integration tests)**:
  ```bash
  python -m unittest discover -s tests -p "test_*.py" -v
  ```

---

## Project Structure
```
daily-fx-etl/
├── data/
│   └── fx_rates.db            # File SQLite database (gitignored)
├── logs/
│   └── fx_etl.log             # File log hệ thống (gitignored)
├── fx_etl/
│   ├── __init__.py            # Package marker & metadata
│   ├── api.py                 # Hàm gọi API tỷ giá với timeout, HTTP error handling & retry
│   ├── db.py                  # Khởi tạo schema SQLite, kết nối và câu lệnh INSERT OR REPLACE
│   ├── service.py             # Điều phối pipeline ETL & thuật toán so sánh tỷ giá N ngày
│   └── cli.py                 # CLI entrypoint phân nhánh: fetch, report, status
├── tests/
│   ├── __init__.py
│   ├── test_api.py            # Kiểm thử API client: mock HTTP success, network error, retry
│   ├── test_db.py             # Kiểm thử SQLite schema, idempotency (chèn 2 lần cùng ngày)
│   └── test_service.py        # Kiểm thử tính toán so sánh tỷ giá & fallback ngày nghỉ
├── scripts/
│   ├── cron_job.sh            # Template chạy tự động trên Linux/macOS/WSL crontab
│   └── task_scheduler.ps1     # Hướng dẫn tạo Task Scheduler trên Windows
├── .github/
│   └── workflows/
│       └── daily_fx.yml       # Template workflow chạy định kỳ trên GitHub Actions
├── .gitignore
├── README.md
└── SPEC.md                    # Bản đặc tả kỹ thuật này
```

---

## Database Schema & Idempotency Design
Bảng `fx_rates` trong `data/fx_rates.db`:

```sql
CREATE TABLE IF NOT EXISTS fx_rates (
    rate_date TEXT NOT NULL,          -- Ngày áp dụng tỷ giá (Định dạng 'YYYY-MM-DD')
    base_currency TEXT NOT NULL,      -- Đồng tiền gốc (Ví dụ: 'USD')
    target_currency TEXT NOT NULL,    -- Đồng tiền đích (Ví dụ: 'VND')
    rate REAL NOT NULL,               -- Tỷ giá (1 base_currency = rate target_currency)
    fetched_at TEXT NOT NULL,         -- Thời điểm script thực hiện cào ('YYYY-MM-DD HH:MM:SS')
    PRIMARY KEY (rate_date, base_currency, target_currency)
);

CREATE INDEX IF NOT EXISTS idx_fx_date_currency 
ON fx_rates (base_currency, target_currency, rate_date);
```

**Cơ chế Idempotency:**
```sql
INSERT INTO fx_rates (rate_date, base_currency, target_currency, rate, fetched_at)
VALUES (?, ?, ?, ?, ?)
ON CONFLICT(rate_date, base_currency, target_currency) 
DO UPDATE SET 
    rate = excluded.rate,
    fetched_at = excluded.fetched_at;
```
*(Hoặc dùng `INSERT OR REPLACE INTO fx_rates ...` tương thích với SQLite)*
Khi chạy 2 lần trong 1 ngày, bản ghi cũ sẽ được cập nhật thời điểm lấy mới nhất mà không sinh dòng trùng lặp.

---

## Code Style & Implementation Patterns
- Tuân thủ PEP 8, sử dụng Type Hints đầy đủ.
- Xử lý lỗi ngoại lệ rõ ràng, không nuốt lỗi (`never bare except:`).
- Mẫu code cho hàm gọi API có retry & exponential backoff:

```python
import time
import json
import logging
from typing import Dict, Any, Optional
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError

logger = logging.getLogger(__name__)

def fetch_exchange_rates(
    base: str = "USD", 
    max_retries: int = 3, 
    backoff_factor: float = 1.5,
    timeout: float = 10.0
) -> Dict[str, Any]:
    """
    Fetch latest FX rates from open.er-api.com with automatic retry and backoff.
    """
    url = f"https://open.er-api.com/v6/latest/{base.upper()}"
    headers = {"User-Agent": "DailyFxETL/1.0"}
    req = Request(url, headers=headers)
    
    last_error: Optional[Exception] = None
    for attempt in range(1, max_retries + 1):
        try:
            logger.info("Calling API: %s (attempt %d/%d)", url, attempt, max_retries)
            with urlopen(req, timeout=timeout) as response:
                if response.status == 200:
                    data = json.loads(response.read().decode("utf-8"))
                    if data.get("result") == "success":
                        return data
                    raise ValueError(f"API returned non-success result: {data.get('error-type')}")
                raise HTTPError(url, response.status, "Non-200 status code", response.headers, None)
        except (URLError, TimeoutError, ValueError) as exc:
            last_error = exc
            logger.warning("Attempt %d failed: %s", attempt, exc)
            if attempt < max_retries:
                sleep_sec = backoff_factor ** (attempt - 1)
                time.sleep(sleep_sec)
                
    raise RuntimeError(f"Failed to fetch rates after {max_retries} attempts") from last_error
```

---

## Comparison Logic (7 Days Ago)
Khi so sánh tỷ giá hôm nay $R_{today}$ với tỷ giá tuần trước $R_{past}$:
1. Tìm bản ghi có ngày chính xác là $Today - 7\text{ days}$.
2. Nếu ngày đó không có dữ liệu (do API nghỉ cuối tuần, hoặc script chưa chạy ngày đó), tìm bản ghi gần nhất trước ngày $Today - 7\text{ days}$ (trong vòng 14 ngày đổ lại).
3. Công thức:
   - Thay đổi tuyệt đối: $\Delta = R_{today} - R_{past}$
   - Thay đổi phần trăm: $\% = \frac{R_{today} - R_{past}}{R_{past}} \times 100\%$
4. Hiển thị dạng bảng trực quan trên Terminal với ký hiệu đổi màu hoặc mũi tên: `▲ +0.45%`, `▼ -0.12%`, hoặc `= 0.00%`.

---

## Testing Strategy
- **Framework**: `unittest` tích hợp sẵn trong Python (chạy không cần cài đặt thêm).
- **Test cases chính**:
  1. `test_api.py`:
     - Test parse response thành công khi API trả về JSON hợp lệ.
     - Test retry thành công ở lần thứ 2 sau khi lần 1 bị timeout (dùng `unittest.mock`).
     - Test bắn ra `RuntimeError` khi vượt quá `max_retries`.
  2. `test_db.py`:
     - Test tạo schema tự động nếu DB chưa tồn tại.
     - Test **Idempotency**: Ghi 2 lần cùng `rate_date` và cặp tiền tệ -> tổng số bản ghi trong DB vẫn là 1.
     - Test kiểm tra `has_rates_for_date(date)` trả về True/False chính xác.
  3. `test_service.py`:
     - Test logic so sánh khi có đủ dữ liệu đúng ngày T-7.
     - Test logic so sánh khi thiếu ngày T-7 (fallback về ngày gần nhất).
     - Test trường hợp chưa có bất kỳ dữ liệu lịch sử nào (hiển thị thông báo thân thiện: "Không có dữ liệu 7 ngày trước để so sánh").

---

## Boundaries
- **Always do**:
  - Luôn sử dụng parameterized query (`?`) để tránh SQL injection.
  - Luôn cấu hình timeout rõ ràng khi gọi HTTP request (mặc định 10s).
  - Luôn ghi log cả trạng thái thành công và thất bại với thời gian cụ thể.
  - Luôn đảm bảo pipeline chạy an toàn (idempotent), không xóa đè dữ liệu của các ngày khác.
- **Ask first**:
  - Thêm bất kỳ thư viện bên thứ ba nào (như `requests`, `pandas`, `rich`, `SQLAlchemy`) thay vì giữ Zero-External-Dependencies.
  - Thay đổi nguồn API cung cấp tỷ giá.
- **Never do**:
  - Không hardcode API key hoặc thông tin nhạy cảm.
  - Không dùng lệnh `DELETE FROM fx_rates` không có điều kiện.
  - Không nuốt lỗi (silent fail) khi gọi API hoặc ghi DB mà không log.

---

## Success Criteria
1. Chạy `python -m fx_etl.cli fetch` thành công: Lấy được tỷ giá USD sang ít nhất VND, EUR, JPY, GBP và lưu vào `data/fx_rates.db`.
2. Kiểm tra Idempotency: Chạy lại lệnh `fetch` lần 2 trong cùng ngày -> số lượng bản ghi trong DB không tăng, giá trị `fetched_at` được cập nhật.
3. Chạy `python -m fx_etl.cli status` hiển thị chính xác trạng thái cào tỷ giá của ngày hôm nay.
4. Chạy `python -m fx_etl.cli report` hiển thị bảng so sánh tỷ giá rõ ràng (Hôm nay vs 7 ngày trước, kèm % biến động).
5. 100% các unit test trong thư mục `tests/` vượt qua (`OK`).
6. Cung cấp file hướng dẫn và script tự động hóa (Cron job Linux và Task Scheduler Windows).

---

## Open Questions & Clarifications
1. **Phạm vi tiền tệ mặc định**: Bạn có muốn cố định danh sách ngoại tệ theo dõi là `USD -> VND, EUR, JPY, GBP` không, hay muốn bổ sung thêm đồng tiền nào khác (ví dụ: `CNY`, `SGD`, `AUD`, `CAD`)?
2. **Thư viện bên ngoài vs Zero-Dependencies**: Bạn muốn giữ toàn bộ dự án bằng **Python Standard Library** (chạy ngay không cần cài đặt `pip install`) hay bạn muốn dùng thêm các thư viện phổ biến như `requests`, `rich` (để format bảng CLI đẹp mắt) và `pytest`?
3. **Hình thức xem báo cáo**: Bạn ưu tiên câu lệnh CLI xuất bảng terminal (`cli report`) hay muốn thêm cả một trang web HTML/Flask đơn giản chạy local để xem qua trình duyệt?

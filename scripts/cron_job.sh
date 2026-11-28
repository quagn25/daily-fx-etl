#!/usr/bin/env bash
#
# cron_job.sh - Script chạy tự động Daily FX ETL qua cron
#
# Cách cài đặt vào crontab:
# 1. Cấp quyền thực thi: chmod +x scripts/cron_job.sh
# 2. Mở crontab: crontab -e
# 3. Thêm dòng sau để chạy mỗi sáng lúc 07:00:
#    0 7 * * * /duong/dan/den/daily-fx-etl/scripts/cron_job.sh >> /duong/dan/den/daily-fx-etl/logs/cron.log 2>&1
#

set -euo pipefail

# Chuyển đến thư mục gốc của dự án
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_DIR"

echo "=== [$(date '+%Y-%m-%d %H:%M:%S')] Starting Daily FX ETL ==="

# Chạy lệnh fetch
python3 -m fx_etl.cli fetch

# In báo cáo so sánh
python3 -m fx_etl.cli report

echo "=== [$(date '+%Y-%m-%d %H:%M:%S')] Daily FX ETL finished successfully ==="

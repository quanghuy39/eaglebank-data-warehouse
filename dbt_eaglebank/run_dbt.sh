#!/usr/bin/env bash
# Chạy dbt trong container Airflow (Linux). Trên Windows dùng run_dbt.ps1.
# Cách dùng:  bash run_dbt.sh debug
#             bash run_dbt.sh build
# File này phải lưu kiểu xuống dòng LF (xem .gitattributes ở thư mục gốc).

# Dừng ngay khi có lệnh lỗi, dùng biến chưa khai báo, hoặc một lệnh trong chuỗi | bị lỗi
set -euo pipefail

# --- 1. Các đường dẫn ---
PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"   # thư mục dbt_eaglebank (= /opt/kho/dbt_eaglebank)
ENV_FILE="$PROJECT_DIR/../.env"                # kho/.env được mount vào /opt/kho/.env
DBT="/opt/dbt-venv/bin/dbt"                    # dbt cài trong venv riêng (xem airflow/Dockerfile)

if [ ! -f "$ENV_FILE" ]; then
    echo "Không tìm thấy file .env: $ENV_FILE" >&2
    exit 1
fi

# --- 2. Lấy NEON_CONNECTION_STRING từ .env ---
# Không dùng "source .env" vì:
#   - file lưu trên Windows có ký tự \r (CRLF) ở cuối dòng
#   - chuỗi kết nối có dấu & mà bash sẽ hiểu là lệnh chạy nền
# Nên chỉ lấy đúng dòng cần, bỏ \r và dấu nháy bao quanh (nếu có).
# "|| true": không có dòng nào thì grep báo lỗi; để kiểm tra rỗng ở dưới tự báo lỗi rõ hơn.
NEON_CONNECTION_STRING=$( (grep -E '^NEON_CONNECTION_STRING=' "$ENV_FILE" || true) | head -n 1 \
    | cut -d= -f2- | tr -d '\r' | sed -e "s/^[\"']//" -e "s/[\"']$//")
if [ -z "$NEON_CONNECTION_STRING" ]; then
    echo "Thiếu NEON_CONNECTION_STRING trong $ENV_FILE" >&2
    exit 1
fi
export NEON_CONNECTION_STRING

# --- 3. Tách chuỗi postgresql://user:password@host:port/dbname?... thành các biến profiles.yml cần ---
# Dùng Python có sẵn trong container (urllib.parse). unquote đổi ký tự mã hóa (vd %40) về ký tự gốc (@).
# Chuỗi được đọc qua biến môi trường, không truyền làm tham số, để mật khẩu không lộ trong danh sách tiến trình.
part() {
    python3 -c "import os, urllib.parse as u; p = u.urlsplit(os.environ['NEON_CONNECTION_STRING']); print(u.unquote(str($1 or '')))"
}
DBT_PG_HOST="$(part 'p.hostname')"
DBT_PG_PORT="$(part 'p.port or 5432')"          # chuỗi không ghi port thì dùng 5432
DBT_PG_USER="$(part 'p.username')"
DBT_PG_PASSWORD="$(part 'p.password')"
DBT_PG_DBNAME="$(part "p.path.lstrip('/')")"
if [ -z "$DBT_PG_HOST" ] || [ -z "$DBT_PG_USER" ] || [ -z "$DBT_PG_PASSWORD" ] || [ -z "$DBT_PG_DBNAME" ]; then
    echo "NEON_CONNECTION_STRING thiếu host, user, password hoặc tên database." >&2
    exit 1
fi
export DBT_PG_HOST DBT_PG_PORT DBT_PG_USER DBT_PG_PASSWORD DBT_PG_DBNAME

# --- 4. Cấu hình dbt ---
export DBT_PROFILES_DIR="$PROJECT_DIR"              # dùng chung profiles.yml với Windows
export PYTHONUTF8=1                                 # đọc file .yml/.sql có tiếng Việt bằng UTF-8
# target/ và logs/ ghi vào airflow/logs/dbt trên máy (/opt/airflow/logs/dbt trong container),
# để không ghi đè dbt_eaglebank/target và dbt_eaglebank/logs của lần chạy trên Windows
export DBT_TARGET_PATH=/opt/airflow/logs/dbt/target
export DBT_LOG_PATH=/opt/airflow/logs/dbt/logs
export DBT_USE_COLORS=false                         # log trên Airflow UI không bị chèn mã màu
export DBT_SEND_ANONYMOUS_USAGE_STATS=false         # không gửi thống kê sử dụng ra ngoài

# --- 5. Chạy dbt với các tham số truyền vào ---
# exec: tiến trình dbt thay chỗ script, nên mã thoát của dbt (0 = đạt, khác 0 = lỗi)
# cũng là mã thoát của script -> BashOperator dựa vào đó để báo task thành công hay thất bại.
cd "$PROJECT_DIR"
exec "$DBT" "$@"

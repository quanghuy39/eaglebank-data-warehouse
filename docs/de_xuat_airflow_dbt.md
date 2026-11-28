> Ghi chú: đây là bản đề xuất trước khi làm. Cách làm cuối cùng (venv /opt/dbt-venv, log ở airflow/logs/dbt) xem tại docs/bao_cao_airflow_dbt.md.

# Đề xuất: thêm task dbt_build vào DAG Airflow

Ngày khảo sát: 28/11/2026. Tài liệu này chỉ khảo sát và đề xuất, chưa sửa file nào. Các đoạn code bên dưới là bản nháp để duyệt.

## 0. Kết quả kiểm tra nhanh

| Mục kiểm tra | Kết quả |
|---|---|
| 4 container Airflow + Postgres | Đều `healthy` |
| Python trong container | **3.13.18** (máy Windows đang dùng 3.12.10) |
| Airflow cài ở đâu | Môi trường ảo `/home/airflow/.local`; Python gốc ở `/usr/python` |
| dbt trong container | Chưa cài |
| Biến môi trường trong container | Chỉ có `AIRFLOW_UID` và `AIRFLOW__API_AUTH__JWT_SECRET`. **Không có** `NEON_CONNECTION_STRING` hay `R2_*` |
| `EXPECTED_ROWS` trong `etl/verify_staging.py` | **Đã cập nhật** theo số sau khi bỏ User: stg_client 4500, stg_disposition 4500, stg_crm_events 19603, stg_call_center 2110 |

### Thư viện có thể xung đột với dbt-core 1.11.17

So yêu cầu của dbt-core 1.11.17, dbt-common, dbt-adapters và dbt-postgres 1.11.0 với các bản đang cài trong môi trường Airflow:

| Thư viện | Bản trong Airflow | dbt yêu cầu | Kết luận |
|---|---|---|---|
| **pathspec** | **1.1.1** | dbt-core: **< 0.13** | **Xung đột.** Cài chung, pip sẽ hạ pathspec xuống, có thể làm hỏng Airflow (Airflow dùng pathspec để đọc `.airflowignore`) |
| protobuf | 6.33.6 | >= 6.0, < 7.0 | Khớp |
| jinja2 | 3.1.6 | >= 3.1.3, < 4 | Khớp |
| click | 8.5.0 | >= 8.3.0, < 9 | Khớp |
| jsonschema | 4.26.0 | >= 4.19.1, < 5 | Khớp |
| sqlparse | 0.6.1 | >= 0.5.5, < 0.7 | Khớp |
| isodate | 0.7.2 | >= 0.6, < 0.8 | Khớp |
| pydantic | 2.14.2 | < 3 | Khớp |
| psycopg2-binary | 2.9.13 | >= 2.9, < 3 | Khớp |
| networkx, agate, mashumaro, deepdiff, daff, snowplow-tracker | Chưa cài | | Sẽ được cài thêm. Không xung đột nhưng làm môi trường Airflow phình ra |

## a. Hiện trạng

**Image:** `kho-airflow:3.4.0`, build từ `airflow/Dockerfile`:
- `FROM apache/airflow:3.4.0`
- Cài thêm `duckdb==2.0.0`, `python-dotenv==1.2.4`, ghim kèm `apache-airflow==3.4.0`
- Cài sẵn 2 extension DuckDB: `httpfs`, `postgres`

**Volume** (khai báo chung cho mọi container Airflow):

| Trên máy | Trong container | Mục đích |
|---|---|---|
| `airflow/dags` | `/opt/airflow/dags` | File DAG |
| `airflow/logs` | `/opt/airflow/logs` | Log task |
| `kho/` (cả thư mục, `..`) | `/opt/kho` | Script ETL, `kho/.env`, và **cả `dbt_eaglebank`** |
| volume `postgres-db-volume` | Postgres | Metadata của Airflow |

Thư mục mount hiện quyền `rwxrwxrwx`. Container chạy bằng user `airflow` (uid 50000, nhóm root), nên ghi được vào `/opt/kho`.

**Biến môi trường đi vào container theo 2 đường:**
1. `airflow/.env`: Docker Compose tự đọc file này để thay `${AIRFLOW_UID}` và `${AIRFLOW_JWT_SECRET}` trong `docker-compose.yaml`. Chỉ 2 biến này vào container.
2. `kho/.env`: **không** vào biến môi trường của container. File chỉ được mount vào `/opt/kho/.env`, và mỗi script ETL tự đọc bằng `load_dotenv()`. Vì vậy dbt cũng phải tự đọc file này (xem mục d).

**Cổng:** chỉ `airflow-apiserver` mở `0.0.0.0:8081 → 8080`, tức máy khác trong cùng mạng cũng truy cập được. Postgres không mở cổng ra ngoài.

## b. Cách cài dbt vào image

| | Cách 1: venv riêng cho dbt | Cách 2: cài chung với Airflow |
|---|---|---|
| Làm gì | Tạo môi trường ảo `/home/airflow/dbt_venv`, cài dbt vào đó | Thêm `dbt-core`, `dbt-postgres` vào lệnh `pip install` hiện có |
| Xung đột thư viện | Không. Hai môi trường tách biệt | **Có:** pathspec (mục 0). Sau này nâng Airflow hoặc dbt có thể phát sinh thêm |
| Gọi dbt | Đường dẫn đầy đủ `/home/airflow/dbt_venv/bin/dbt` | Lệnh `dbt` có sẵn |
| Dung lượng image | Lớn hơn khoảng vài chục MB (cài trùng vài thư viện) | Nhỏ hơn một chút |
| Độ phức tạp | Thêm 1 lệnh `RUN` | Thêm 2 dòng |

**Chọn Cách 1 (venv riêng).** Cách 2 đã xung đột ngay với pathspec, và đây cũng là cách dbt khuyến nghị khi chạy cùng Airflow. Đổi lại chỉ phải thêm 1 lệnh `RUN`.

Bản nháp thêm vào cuối `airflow/Dockerfile`:

```dockerfile
# Cài dbt vào môi trường ảo riêng, tách khỏi thư viện của Airflow
# (dbt-core cần pathspec < 0.13, Airflow đang dùng pathspec 1.1.1).
# Tạo venv từ Python gốc /usr/python, không từ venv của Airflow.
# Phiên bản phải khớp dbt_eaglebank/requirements-dbt.txt
RUN /usr/python/bin/python3 -m venv /home/airflow/dbt_venv \
 && /home/airflow/dbt_venv/bin/pip install --no-cache-dir \
        "dbt-core==1.11.17" \
        "dbt-postgres==1.11.0"
```

Phiên bản phải ghi trực tiếp trong Dockerfile vì Docker chỉ đọc được file nằm trong thư mục `airflow/` (build context). Không `COPY` được `../dbt_eaglebank/requirements-dbt.txt` nếu không đổi build context. Hệ quả là phiên bản dbt nằm ở 2 nơi, khi nâng phải sửa cả hai (xem phần quyết định ở mục g).

dbt-core 1.11 yêu cầu Python >= 3.10, nên Python 3.13 trong container dùng được. Nếu bước build báo lỗi cài đặt, nghi đầu tiên là chênh lệch 3.12/3.13.

## c. Mount dbt_eaglebank và quyền ghi target/, logs/

**Không cần mount thêm.** `dbt_eaglebank` đã nằm sẵn ở `/opt/kho/dbt_eaglebank` nhờ volume `..:/opt/kho`. Quyền ghi cũng đã đủ.

**Vấn đề:** nếu để mặc định, dbt trong container sẽ ghi vào đúng `dbt_eaglebank/target/` và `dbt_eaglebank/logs/` mà lần chạy trên Windows đang dùng. Hai bên ghi đè `manifest.json`, `partial_parse.msgpack` và `dbt.log` của nhau.

**Đề xuất:** trong container, cho dbt ghi ra `/tmp/dbt/target` và `/tmp/dbt/logs` bằng biến `DBT_TARGET_PATH` và `DBT_LOG_PATH` (đặt trong `run_dbt.sh`, mục d).
- Thư mục `target/` và `logs/` trên Windows giữ nguyên, không bị đụng tới.
- Không cần sửa `.gitignore`.
- Mất khi container khởi động lại. Không sao, vì toàn bộ output của `dbt build` đã nằm trong log task trên Airflow UI.
- Mỗi lần chạy, dbt phải đọc lại project từ đầu do không còn `partial_parse.msgpack`. Project nhỏ nên chỉ chậm vài giây.

Cách khác nếu muốn giữ file lại để xem: `DBT_TARGET_PATH=/opt/airflow/logs/dbt/target`, tức thư mục `airflow/logs/dbt/` trên máy, đã được gitignore. Xem phần quyết định ở mục g.

## d. Chạy dbt trên Linux: run_dbt.sh

Giữ nguyên `run_dbt.ps1` cho Windows. Thêm `dbt_eaglebank/run_dbt.sh` làm đúng các việc đó trong container. `profiles.yml` **không đổi**: cả hai script đều tạo cùng các biến `DBT_PG_*`.

**Không dùng `source .env`**, vì 2 lý do đã kiểm tra trên file thật:
- `kho/.env` đang lưu kiểu xuống dòng CRLF (Windows). Nếu `source`, giá trị sẽ dính ký tự `\r` ở cuối.
- `NEON_CONNECTION_STRING` có dấu `?` và `&` và không có dấu nháy. Bash sẽ hiểu `&` là lệnh chạy nền, làm hỏng chuỗi.

Vì vậy script chỉ đọc đúng dòng `NEON_CONNECTION_STRING`, bỏ `\r` và dấu nháy, rồi dùng Python có sẵn trong container (`urllib.parse`) để tách chuỗi. Python cũng tự đổi các ký tự mã hóa kiểu `%40` về ký tự gốc, giống `UnescapeDataString` trong bản `.ps1`.

Bản nháp `dbt_eaglebank/run_dbt.sh`:

```bash
#!/usr/bin/env bash
# Chạy dbt trong container Airflow (Linux). Trên Windows dùng run_dbt.ps1.
# Cách dùng:  bash run_dbt.sh debug
#             bash run_dbt.sh build
set -euo pipefail    # dừng ngay khi có lệnh lỗi hoặc dùng biến chưa khai báo

PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"     # thư mục dbt_eaglebank
ENV_FILE="$PROJECT_DIR/../.env"
DBT="/home/airflow/dbt_venv/bin/dbt"             # dbt trong venv riêng (mục b)

# --- 1. Lấy NEON_CONNECTION_STRING từ kho/.env ---
# Không "source" cả file: file lưu trên Windows có \r cuối dòng,
# và dấu & trong chuỗi kết nối sẽ bị bash hiểu sai.
NEON_CONNECTION_STRING=$(grep -E '^NEON_CONNECTION_STRING=' "$ENV_FILE" | head -n 1 \
    | cut -d= -f2- | tr -d '\r' | sed -e "s/^[\"']//" -e "s/[\"']$//")
if [ -z "$NEON_CONNECTION_STRING" ]; then
    echo "Thiếu NEON_CONNECTION_STRING trong $ENV_FILE" >&2
    exit 1
fi
export NEON_CONNECTION_STRING

# --- 2. Tách chuỗi postgresql://user:password@host:port/dbname?... ---
# Đọc chuỗi qua biến môi trường (không truyền làm tham số) để mật khẩu không lộ trong danh sách tiến trình.
part() {
    python3 -c "import os, urllib.parse as u; p = u.urlsplit(os.environ['NEON_CONNECTION_STRING']); print(u.unquote(str($1 or '')))"
}
export DBT_PG_HOST="$(part 'p.hostname')"
export DBT_PG_PORT="$(part 'p.port or 5432')"      # chuỗi không ghi port thì dùng 5432
export DBT_PG_USER="$(part 'p.username')"
export DBT_PG_PASSWORD="$(part 'p.password')"
export DBT_PG_DBNAME="$(part "p.path.lstrip('/')")"
if [ -z "$DBT_PG_HOST" ] || [ -z "$DBT_PG_USER" ] || [ -z "$DBT_PG_PASSWORD" ] || [ -z "$DBT_PG_DBNAME" ]; then
    echo "NEON_CONNECTION_STRING thiếu host, user, password hoặc tên database." >&2
    exit 1
fi

# --- 3. Cấu hình dbt ---
export DBT_PROFILES_DIR="$PROJECT_DIR"          # dùng chung profiles.yml với Windows
export PYTHONUTF8=1                             # đọc file .yml/.sql có tiếng Việt bằng UTF-8
export DBT_TARGET_PATH=/tmp/dbt/target          # không ghi đè target/ của lần chạy trên Windows
export DBT_LOG_PATH=/tmp/dbt/logs               # không ghi đè logs/ của lần chạy trên Windows
export DBT_USE_COLORS=false                     # log trên Airflow UI không bị mã màu
export DBT_SEND_ANONYMOUS_USAGE_STATS=false     # không gửi thống kê sử dụng ra ngoài

# --- 4. Chạy dbt; exec để mã thoát của dbt thành mã thoát của script ---
cd "$PROJECT_DIR"
exec "$DBT" "$@"
```

Trong container đã có sẵn `LANG=C.UTF-8`, nên `PYTHONUTF8=1` không bắt buộc. Tôi vẫn giữ để giống bản Windows.

### Giữ run_dbt.sh ở kiểu xuống dòng LF

Máy này đang đặt `git config core.autocrlf=true`, và repo chưa có `.gitattributes`. Nếu không làm gì, git sẽ đổi file `.sh` sang CRLF khi checkout. Bash trong container sẽ báo lỗi kiểu `$'\r': command not found`.

1. Tạo `kho/.gitattributes`:

   ```gitattributes
   # Script chạy trên Linux luôn dùng LF, kể cả khi checkout trên Windows
   *.sh text eol=lf
   ```

2. Trong VS Code, khi mở `run_dbt.sh`, góc dưới bên phải phải hiện `LF`. Nếu hiện `CRLF`, bấm vào để đổi rồi lưu.
3. Kiểm tra trước khi commit: `git ls-files --eol dbt_eaglebank/run_dbt.sh` phải ra `i/lf w/lf`.
4. Gọi bằng `bash run_dbt.sh ...`, không gọi `./run_dbt.sh`, để không phụ thuộc quyền thực thi (thư mục mount từ Windows không giữ quyền này ổn định).

## e. Task dbt_build

Bản nháp thêm vào `airflow/dags/eaglebank_raw_to_staging.py`, thay 2 dòng comment "Sau này..." ở cuối:

```python
DBT_DIR = "/opt/kho/dbt_eaglebank"

    # 4. Dựng kho data_warehouse: seed + model + test (dbt build).
    #    Có test thất bại thì dbt trả mã lỗi khác 0 nên task báo FAILED.
    #    Không thử lại: test sai thì chạy lại vẫn sai.
    dbt_build = BashOperator(
        task_id="dbt_build",
        bash_command=f"bash {DBT_DIR}/run_dbt.sh build",
        retries=0,
        execution_timeout=timedelta(minutes=20),
    )

    check_r2_sources >> load_staging >> verify_staging >> dbt_build
```

- **Operator:** `BashOperator`, giống 3 task hiện có.
- **Lệnh:** `bash /opt/kho/dbt_eaglebank/run_dbt.sh build`. Lệnh phải kết thúc bằng `build`, không được kết thúc bằng `.sh`. Nếu `bash_command` kết thúc bằng `.sh`, Airflow sẽ hiểu đó là tên file template và báo lỗi `TemplateNotFound`.
- **Khi test thất bại:** `dbt build` trả mã thoát 1, `exec` chuyển mã này ra ngoài, BashOperator đánh task là FAILED, và DAG run báo lỗi. Cần biết rằng các model chạy trước test lỗi vẫn đã được tạo lại. Chỉ các model phía sau model lỗi bị bỏ qua (SKIP). Vì vậy khi DAG lỗi, `data_warehouse` có thể đang ở trạng thái nửa mới nửa cũ.
- **Thời gian chờ:** lần `dbt build` gần nhất trên Windows mất khoảng 23 giây. Đặt `execution_timeout` 20 phút là đủ rộng cho lúc Neon khởi động chậm hoặc mạng chậm, mà vẫn chặn được trường hợp treo vô hạn.
- **Neon đang ngủ:** không cần xử lý thêm. Task `verify_staging` chạy ngay trước đã đánh thức Neon.

## f. Đổi cổng web UI

Trong `airflow/docker-compose.yaml`, service `airflow-apiserver`:

```yaml
    ports:
      - "127.0.0.1:8081:8080"   # chỉ máy này truy cập được: máy:8081 -> container:8080
```

- Vẫn mở bằng http://localhost:8081 như cũ.
- Máy khác trong cùng mạng (wifi trường, quán cà phê) không vào được nữa. Hiện tài khoản đăng nhập là `airflow/airflow` và nằm trong repo public, nên đây là thay đổi nên làm.
- Healthcheck chạy bên trong container nên không bị ảnh hưởng.
- Cần chạy `docker compose up -d` để áp dụng. Lệnh này tạo lại container `airflow-apiserver`.

## g. Bước tiếp theo

### File sẽ tạo hoặc sửa

| File | Việc |
|---|---|
| `airflow/Dockerfile` | Sửa: thêm lệnh `RUN` tạo `dbt_venv` (mục b) |
| `airflow/docker-compose.yaml` | Sửa: cổng thành `127.0.0.1:8081:8080` (mục f) |
| `airflow/dags/eaglebank_raw_to_staging.py` | Sửa: thêm task `dbt_build`, nối `verify_staging >> dbt_build`, cập nhật docstring đầu file |
| `dbt_eaglebank/run_dbt.sh` | Tạo mới, kiểu xuống dòng LF (mục d) |
| `.gitattributes` | Tạo mới: `*.sh text eol=lf` |
| `README.md` | Sửa câu "Hiện Airflow điều phối đoạn R2 → staging. Bước dbt được chạy tay."; sửa sơ đồ mermaid cho Airflow điều phối cả dbt; Bước 3 thêm cách chạy bằng Airflow; ghi chú cổng chỉ mở cho localhost |

Không cần sửa: `profiles.yml`, `run_dbt.ps1`, `requirements-dbt.txt`, `.env`, `.env.example`, `.gitignore`.

Sau khi sửa, lệnh áp dụng sẽ là `docker compose up -d --build` trong `airflow/`. Có thể chạy thử trước khi trigger DAG:

```powershell
docker compose exec airflow-scheduler bash /opt/kho/dbt_eaglebank/run_dbt.sh debug
```

### Rủi ro

1. **Phiên bản dbt nằm ở 2 nơi:** `requirements-dbt.txt` và `Dockerfile`. Nâng một nơi mà quên nơi kia thì Windows và container chạy hai bản khác nhau.
2. **Python 3.12 (Windows) khác 3.13 (container).** dbt 1.11 hỗ trợ cả hai, nhưng nếu có khác biệt hành vi thì chỉ lộ ra khi chạy trong container.
3. **Chạy dbt hai nơi cùng lúc** (Windows và DAG) sẽ cùng dựng lại `data_warehouse`, có thể lỗi hoặc ra bảng lẫn lộn. Nên tránh chạy `run_dbt.ps1 build` khi DAG đang chạy.
4. **Kho nửa mới nửa cũ khi DAG lỗi ở `dbt_build`** (mục e). Power BI refresh đúng lúc đó sẽ thấy số liệu lệch giữa các bảng.
5. **Kiểu xuống dòng của `run_dbt.sh`:** quên `.gitattributes` hoặc editor lưu lại thành CRLF thì task lỗi ngay ở dòng đầu.
6. **Đọc `.env` bằng `grep`:** nếu sau này viết `NEON_CONNECTION_STRING = ...` (có khoảng trắng quanh dấu `=`) hoặc thêm `export ` phía trước thì script không tìm thấy biến và báo thiếu. Script báo lỗi rõ ràng, không chạy sai ngầm.
7. **Image lớn hơn và build lâu hơn** vài phút ở lần đầu vì phải cài thêm dbt.
8. **Tên DAG `eaglebank_raw_to_staging`** không còn đúng nghĩa khi DAG chạy tới tận kho.

### CẦN TÔI QUYẾT ĐỊNH

1. **Tên DAG:** giữ `eaglebank_raw_to_staging`, hay đổi thành tên khác như `eaglebank_pipeline`? Đổi tên thì Airflow coi là DAG mới, lịch sử các lần chạy cũ nằm lại ở DAG cũ.
2. **Nơi ghi target/ và logs/ của dbt trong container:** `/tmp/dbt` (gọn, mất khi restart), hay `/opt/airflow/logs/dbt` (giữ lại trên máy trong `airflow/logs/dbt/`, đã gitignore)?
3. **Phiên bản dbt trong Dockerfile:** chấp nhận ghi tay ở 2 nơi (đề xuất, đơn giản), hay đổi build context sang thư mục `kho/` để Dockerfile đọc thẳng `requirements-dbt.txt`? Cách sau phải sửa thêm `docker-compose.yaml` và các dòng `COPY`/đường dẫn trong Dockerfile.
4. **`execution_timeout`:** 20 phút có phù hợp không?
5. **Cổng `127.0.0.1`:** có thành viên nào trong nhóm cần mở Airflow UI từ máy khác trong mạng không? Nếu có thì giữ như cũ, và nên đổi mật khẩu `airflow/airflow`.
6. **Có giữ `run_dbt.ps1` không?** Đề xuất là giữ, để vẫn chạy dbt trực tiếp trên Windows khi phát triển model.

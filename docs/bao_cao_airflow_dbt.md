# Báo cáo: thêm dbt_build vào DAG Airflow

Ngày thực hiện: 28/11/2026. Làm theo `docs/de_xuat_airflow_dbt.md`, với các quyết định đã chốt:

1. Đổi tên DAG thành `eaglebank_raw_to_dw`.
2. dbt trong container ghi `target/` và `logs/` vào `airflow/logs/dbt`.
3. Phiên bản dbt ghi tay trong Dockerfile.
4. `execution_timeout` 20 phút.
5. Web UI chỉ mở ở `127.0.0.1:8081`.
6. Giữ nguyên `run_dbt.ps1`.

Chưa commit, chưa push. Không sửa ETL, model dbt, hay `.env`.

## 1. File đã tạo, sửa, xóa

| File | Thay đổi |
|---|---|
| `airflow/Dockerfile` | Thêm lệnh tạo venv `/opt/dbt-venv` (chạy bằng `USER root`, xong trả lại `USER airflow`), cài `dbt-core==1.11.17`, `dbt-postgres==1.11.0` |
| `airflow/docker-compose.yaml` | Cổng `"8081:8080"` → `"127.0.0.1:8081:8080"`. Không đổi gì khác |
| `airflow/dags/eaglebank_raw_to_staging.py` | **Xóa**, thay bằng file dưới |
| `airflow/dags/eaglebank_raw_to_dw.py` | **Tạo mới**: dag_id `eaglebank_raw_to_dw`; giữ nguyên 3 task cũ, thêm `dbt_build` (`bash /opt/kho/dbt_eaglebank/run_dbt.sh build`, `retries=0`, `execution_timeout=20 phút`) |
| `dbt_eaglebank/run_dbt.sh` | **Tạo mới**, kiểu xuống dòng LF (đã kiểm tra: 0 byte CR) |
| `.gitattributes` | **Tạo mới**: `*.sh text eol=lf` |
| `README.md` | Sửa mô tả kiến trúc, sơ đồ mermaid (Airflow điều phối cả dbt), tên DAG, mục Cách chạy, ghi chú web UI chỉ mở ở localhost |
| `docs/bao_cao_airflow_dbt.md` | File này |

Khác với bản đề xuất ở 2 chỗ, theo yêu cầu lần này:
- Venv ở `/opt/dbt-venv`, thay cho `/home/airflow/dbt_venv`.
- Log ghi vào `/opt/airflow/logs/dbt`, thay cho `/tmp/dbt`.

Các đoạn tương ứng trong `de_xuat_airflow_dbt.md` vì thế đã cũ.

Vì file DAG được đổi tên mà không dùng `git mv`, `git status` sẽ hiện 1 file bị xóa (`D`) và 1 file mới (`??`). Khi `git add` cả hai, git sẽ tự nhận ra đây là đổi tên.

## 2. Kết quả chạy thử (bước g)

| Kiểm tra | Kết quả |
|---|---|
| `docker compose build` | Thành công |
| `docker compose up -d` | 4 container đều `healthy`. Cổng apiserver: `127.0.0.1:8081->8080/tcp` |
| `dbt --version` trong venv | dbt-core 1.11.17, postgres 1.11.0, Python 3.13.18 |
| pathspec | venv dbt: 0.12.1. Môi trường Airflow: 1.1.1, vẫn giữ nguyên, không bị đụng |
| `run_dbt.sh debug` | **All checks passed!** (`Connection test: [OK connection ok]`), mã thoát 0 |
| `run_dbt.sh build` | **PASS=94 WARN=0 ERROR=0 SKIP=0 TOTAL=94**, mã thoát 0 |
| Thời gian `dbt build` trong container | **23,05 giây** theo dbt; khoảng 29 giây tính cả `docker compose exec` (trên Windows trước đây: 23,4 giây) |
| Log dbt trên Windows | `airflow/logs/dbt/logs/dbt.log` (khoảng 290 KB) và `airflow/logs/dbt/target/` (manifest, run_results, ...) |
| `dbt_eaglebank/target`, `dbt_eaglebank/logs` | Không bị ghi: thời điểm sửa vẫn là 14:55, của lần chạy trên Windows |
| Mật khẩu trong `airflow/logs/dbt` | Không có (quét cả thư mục, 0 file chứa mật khẩu) |
| `airflow/logs/dbt` có bị git bỏ qua không | Có, theo dòng `airflow/logs/` trong `.gitignore` |
| `airflow dags list` | Có `eaglebank_raw_to_dw`; 4 task: check_r2_sources, load_staging, verify_staging, dbt_build |
| `airflow dags list-import-errors` | `No data found` (không có lỗi import) |
| DAG cũ `eaglebank_raw_to_staging` | Vẫn còn trong metadata nhưng đã `is_stale = True` vì file không còn |

**Chưa chạy cả DAG.** Bước trên chỉ chạy `run_dbt.sh` trực tiếp bằng `docker compose exec`.

## 3. Lệnh để tự chạy toàn bộ DAG và xem log

Chạy trong PowerShell, tại thư mục `kho\airflow`.

**Chạy DAG:** mở http://localhost:8081 → DAG `eaglebank_raw_to_dw` → Trigger. Hoặc dùng dòng lệnh:

```powershell
docker compose exec airflow-scheduler airflow dags trigger eaglebank_raw_to_dw
```

**Xem trạng thái:**

```powershell
# các lần chạy và trạng thái (queued / running / success / failed)
docker compose exec airflow-scheduler airflow dags list-runs eaglebank_raw_to_dw

# trạng thái từng task của một lần chạy (run_id lấy từ lệnh trên)
docker compose exec airflow-scheduler airflow tasks states-for-dag-run eaglebank_raw_to_dw "<run_id>"
```

**Xem log:**
- Trên web UI: bấm vào ô của task → tab Logs. Output của `dbt build` nằm trong log task `dbt_build`.
- Trên máy: log từng task ở `airflow\logs\dag_id=eaglebank_raw_to_dw\`, log chi tiết của dbt ở `airflow\logs\dbt\logs\dbt.log`.

```powershell
Get-Content ..\airflow\logs\dbt\logs\dbt.log -Tail 20
```

**Chạy riêng dbt trong container**, không chạy cả DAG:

```powershell
docker compose exec airflow-scheduler bash /opt/kho/dbt_eaglebank/run_dbt.sh build
```

Nếu chạy lệnh này trong Git Bash thay vì PowerShell, phải thêm `MSYS_NO_PATHCONV=1` phía trước. Nếu không, Git Bash sẽ đổi `/opt/...` thành đường dẫn Windows.

**Xóa hẳn DAG cũ khỏi danh sách** (tùy chọn, xóa luôn lịch sử chạy cũ):

```powershell
docker compose exec airflow-scheduler airflow dags delete eaglebank_raw_to_staging -y
```

## 4. Rủi ro còn lại

1. **Chưa chạy thử cả DAG từ đầu đến cuối.** Riêng `dbt_build` đã chạy được bằng `exec`, nhưng chưa chạy qua scheduler.
2. **Phiên bản dbt nằm ở 2 nơi:** `requirements-dbt.txt` và `airflow/Dockerfile`. Nâng một nơi phải sửa nơi kia, rồi build lại image.
3. **Windows dùng Python 3.12, container dùng 3.13.** Lần này cả hai đều đạt 94/94.
4. **Không nên chạy dbt ở hai nơi cùng lúc** (`run_dbt.ps1` và DAG), vì cả hai cùng dựng lại `data_warehouse`.
5. **Khi `dbt_build` lỗi, kho có thể ở trạng thái nửa mới nửa cũ.** Các model đã chạy xong vẫn được thay, chỉ các model phía sau bị bỏ qua.
6. **`dbt.log` ghi thêm vào sau mỗi lần chạy.** File có ghi host và user Neon (không có mật khẩu). File này nằm trong `airflow/logs/`, đã gitignore, nên chỉ ở trên máy.
7. **`run_dbt.sh` đọc `.env` theo đúng dạng `NEON_CONNECTION_STRING=...`.** Nếu viết thêm khoảng trắng quanh `=` hoặc thêm `export ` phía trước, script sẽ báo thiếu biến và dừng với mã lỗi 1.
8. **Tài khoản web UI vẫn là `airflow/airflow`.** Đã giảm rủi ro bằng cách chỉ mở cổng ở `127.0.0.1`.
9. **DAG cũ còn trong metadata Airflow** (stale). Không chạy được nữa, có thể xóa bằng lệnh ở mục 3.

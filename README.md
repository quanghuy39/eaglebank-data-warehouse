# Kho dữ liệu Eagle National Bank

Đồ án môn **Data warehouse and business intelligence**: xây dựng kho dữ liệu cho bộ dữ liệu Eagle National Bank (bộ Berka mở rộng, kèm dữ liệu CRM).

## Kiến trúc

```mermaid
flowchart LR
    R2["Cloudflare R2<br/>CSV thô"] --> DUCK["DuckDB<br/>đọc, làm sạch, kiểm tra"]
    DUCK --> STG[("Neon<br/>schema staging")]
    STG --> DBT["dbt Core<br/>biến đổi, kiểm thử"]
    DBT --> DW[("Neon<br/>schema data_warehouse")]
    DW --> PBI["Power BI"]
    AF["Airflow"] -. điều phối .-> DUCK
    AF -. điều phối .-> DBT
```

DAG `eaglebank_raw_to_dw` trên Airflow chạy toàn bộ luồng từ R2 tới schema `data_warehouse`: kiểm tra file trên R2, nạp staging, đối chiếu số dòng, rồi `dbt build`.

## Cấu trúc thư mục

| Thư mục | Nội dung |
|---|---|
| `airflow/` | Dockerfile, docker-compose và DAG `eaglebank_raw_to_dw` |
| `dbt_eaglebank/` | Project dbt: model dim/fact, seed, test; script chạy `run_dbt.ps1` (Windows) và `run_dbt.sh` (trong container) |
| `docs/` | Tài liệu thiết kế kho và các báo cáo đối chiếu |
| `etl/` | Script Python: kiểm tra kết nối, nạp và đối chiếu dữ liệu staging |

## Dữ liệu

- Nguồn: Kaggle, `https://www.kaggle.com/datasets/kabure/retail-bankingdemodata`
- Bộ dữ liệu gồm 12 file CSV, pipeline sử dụng 11 file:

| File CSV | Bảng staging |
|---|---|
| `completeddistrict.csv` | `stg_district` |
| `completedacct.csv` | `stg_account` |
| `completedclient.csv` | `stg_client` |
| `completeddisposition.csv` | `stg_disposition` |
| `completedcard.csv` | `stg_card` |
| `completedloan.csv` | `stg_loan` |
| `completedtrans.csv` | `stg_trans` |
| `completedorder.csv` | `stg_order` |
| `crm_events.csv` | `stg_crm_events` |
| `crm_call_center_logs.csv` | `stg_call_center` |
| `luxuryloanportfolio.csv` | `stg_luxury_loan` |

Dữ liệu không được đưa lên repo. Tải từ Kaggle về thư mục `data/`, sau đó upload lên bucket R2 của bạn (đặt file ngay ở gốc bucket).

## Kho dữ liệu

Chi tiết từng cột và logic biến đổi: [docs/thiet_ke_dw.md](docs/thiet_ke_dw.md).

### 11 bảng dim

| Bảng | Grain (1 dòng là) |
|---|---|
| `dim_date` | 1 ngày, từ 2011 đến 2018 |
| `dim_district` | 1 quận/thành phố |
| `dim_account` | 1 tài khoản |
| `dim_retail_customer` | 1 khách hàng bán lẻ |
| `dim_luxury_customer` | 1 khách hàng vay cao cấp |
| `dim_loan` | 1 khoản vay bán lẻ |
| `dim_luxury_loan` | 1 khoản vay cao cấp |
| `dim_order` | 1 lệnh chi định kỳ |
| `dim_trans_type` | 1 tổ hợp (type, operation, k_symbol) |
| `dim_crm_issue` | 1 tổ hợp (product, sub_product, issue) |
| `dim_crm_channel` | 1 tổ hợp (submitted_via, company_response, timely_response, consumer_disputed) |

### 4 bảng fact

| Bảng | Grain (1 dòng là) |
|---|---|
| `fct_transactions` | 1 giao dịch |
| `fct_loans_portfolio` | 1 khoản vay bán lẻ × 1 tháng (snapshot cuối tháng) |
| `fct_luxury_loans` | 1 khoản vay cao cấp |
| `fct_crm_support` | 1 khiếu nại, kèm cuộc gọi hỗ trợ nếu có |

## Cách chạy

### Phiên bản đang dùng

| Công cụ | Phiên bản |
|---|---|
| Python | 3.12 |
| dbt-core | 1.11.17 |
| dbt-postgres | 1.11.0 |
| DuckDB | 2.0.0 |
| Airflow | 3.4.0 |

Cần chuẩn bị: một database trên Neon, một bucket trên Cloudflare R2 đã có dữ liệu, và Docker nếu chạy bằng Airflow.

Các lệnh dưới đây dùng PowerShell, bắt đầu từ thư mục gốc của repo.

### Bước 1: Tạo file `.env`

```powershell
Copy-Item .env.example .env
Copy-Item airflow/.env.example airflow/.env   # chỉ cần khi chạy Airflow
```

Mở hai file vừa tạo và thay các chỗ `<điền ...>` theo hướng dẫn trong comment.

### Bước 2: Nạp staging và dựng kho

Chọn một trong hai cách. Mỗi lần chạy sẽ xóa và tạo lại toàn bộ bảng staging và bảng trong `data_warehouse`.

**Cách 1: dùng Airflow (chạy toàn bộ)**

```powershell
cd airflow
docker compose up -d --build
```

Mở http://localhost:8081 rồi trigger DAG `eaglebank_raw_to_dw`. Tài khoản đăng nhập khai báo trong `airflow/docker-compose.yaml`. Web UI chỉ mở cho chính máy này (`127.0.0.1`), máy khác trong mạng không truy cập được.

DAG gồm 4 task: `check_r2_sources` → `load_staging` → `verify_staging` → `dbt_build`. dbt được cài sẵn trong image và ghi log vào `airflow/logs/dbt/`.

**Cách 2: chạy tay trên Windows**

Nạp staging:

```powershell
pip install duckdb==2.0.0 python-dotenv==1.2.4
python etl/check_r2_sources.py   # kiểm tra đủ file trên R2
python etl/load_staging.py       # nạp 11 bảng staging
python etl/verify_staging.py     # đối chiếu số dòng
```

Dựng kho bằng dbt:

```powershell
pip install -r dbt_eaglebank/requirements-dbt.txt
cd dbt_eaglebank
.\run_dbt.ps1 build
```

Lệnh `build` nạp seed, tạo các bảng trong schema `data_warehouse` và chạy test.

## Lưu ý khi làm báo cáo

- `fct_loans_portfolio` là snapshot **lũy kế theo tháng**. Khi tổng hợp phải lọc đúng một kỳ (ví dụ `date_key = 20181231`), nếu không một khoản vay sẽ bị cộng nhiều lần.
- Bảng `seed_trans_type` chỉ là đầu vào để dựng `dim_trans_type`, không dùng cho dashboard.

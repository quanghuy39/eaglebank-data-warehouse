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
```

Hiện Airflow điều phối đoạn R2 → staging. Bước dbt được chạy tay.

## Cấu trúc thư mục

| Thư mục | Nội dung |
|---|---|
| `airflow/` | Dockerfile, docker-compose và DAG `eaglebank_raw_to_staging` |
| `dbt_eaglebank/` | Project dbt: model dim/fact, seed, test và script `run_dbt.ps1` |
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

### Bước 2: Nạp dữ liệu vào staging

Chọn một trong hai cách. Mỗi lần chạy sẽ xóa và tạo lại toàn bộ các bảng staging.

**Cách 1: dùng Airflow**

```powershell
cd airflow
docker compose up -d --build
```

Mở http://localhost:8081 (tài khoản đăng nhập khai báo trong `airflow/docker-compose.yaml`), rồi trigger DAG `eaglebank_raw_to_staging`.

**Cách 2: chạy script trực tiếp**

```powershell
pip install duckdb==2.0.0 python-dotenv==1.2.4
python etl/check_r2_sources.py   # kiểm tra đủ file trên R2
python etl/load_staging.py       # nạp 11 bảng staging
python etl/verify_staging.py     # đối chiếu số dòng
```

### Bước 3: Dựng kho dữ liệu bằng dbt

Nếu đang ở thư mục `airflow/`, quay về thư mục gốc trước (`cd ..`).

```powershell
pip install -r dbt_eaglebank/requirements-dbt.txt
cd dbt_eaglebank
.\run_dbt.ps1 build
```

Lệnh `build` nạp seed, tạo các bảng trong schema `data_warehouse` và chạy test.

## Lưu ý khi làm báo cáo

- `fct_loans_portfolio` là snapshot **lũy kế theo tháng**. Khi tổng hợp phải lọc đúng một kỳ (ví dụ `date_key = 20181231`), nếu không một khoản vay sẽ bị cộng nhiều lần.
- Bảng `seed_trans_type` chỉ là đầu vào để dựng `dim_trans_type`, không dùng cho dashboard.

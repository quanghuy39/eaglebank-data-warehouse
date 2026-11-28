# Báo cáo đối chiếu schema staging với thiết kế kho dữ liệu

Ngày kiểm tra: 28/11/2026. Đối chiếu [thiet_ke_dw.md](thiet_ke_dw.md) với schema `staging` trên Neon bằng truy vấn chỉ đọc, không tạo hay sửa bảng nào.

Kết quả: staging khớp đặc tả ở cả 7 mục. 78 cột mà phần B dùng đều tồn tại, không có kiểu hay độ dài nào gây lỗi khi chuyển sang kiểu thiết kế. **Không có mục nào CẦN TÔI QUYẾT ĐỊNH.**

| Mục | Đặc tả | Thực tế | Kết quả |
|---|---|---|---|
| a. Cột dùng trong phần B | đủ cột | 78/78 cột, 0 thiếu | Khớp |
| b. Số dòng (3 bảng suy ra được từ grain) | 77 / 4.500 / 1.456 | 77 / 4.500 / 1.456 | Khớp |
| c. Tổ hợp (type, operation, k_symbol) | 14 | 14 | Khớp |
| d. Tổ hợp issue / channel CRM | 57 / 136 | 57 / 136 | Khớp |
| e. complaint_id NULL / trùng trong call center | NULL thì bỏ | 0 / 0 | Không phải bỏ dòng nào |
| f. Khoảng ngày | 2011-01-01 đến 2018-12-31 | 0 dòng nằm ngoài | Khớp |
| g. Dung lượng database | không quy định | 151 MB | Ghi nhận |

## a. Cột và kiểu dữ liệu

Kiểu thực tế lấy từ `information_schema.columns`. Cột "Dữ liệu" là độ dài chuỗi lớn nhất hoặc giá trị nhỏ nhất và lớn nhất đang có.

### stg_district

| Cột staging | Kiểu thực tế | Thiết kế dùng cho | Dữ liệu | Kết luận |
|---|---|---|---|---|
| district_id | bigint | dim_district.district_id INT | 1 đến 77 | Khác kiểu (BIGINT → INT), ép an toàn |
| city | character varying | city VARCHAR(100) | dài nhất 14 | Khớp |
| state_name | character varying | state_name VARCHAR(100) | dài nhất 20 | Khớp |
| state_abbrev | character varying | state_abbrev VARCHAR(10) | dài nhất 2 | Khớp |
| region | character varying | region VARCHAR(50) | dài nhất 9 | Khớp |
| division | character varying | division VARCHAR(50) | dài nhất 18 | Khớp |

### stg_account

| Cột staging | Kiểu thực tế | Thiết kế dùng cho | Dữ liệu | Kết luận |
|---|---|---|---|---|
| account_id | character varying | VARCHAR(20), khóa nối | dài nhất 9 | Khớp |
| district_id | integer | FK district_id INT | 1 đến 77 | Khớp |
| frequency | character varying | statement_frequency VARCHAR(40), tính phí sao kê | dài nhất 26 | Khớp |
| created_date | date | DATE, tính số tháng | 2013-01-01 đến 2017-12-29 | Khớp |

### stg_client

| Cột staging | Kiểu thực tế | Thiết kế dùng cho | Dữ liệu | Kết luận |
|---|---|---|---|---|
| client_id | character varying | VARCHAR(20) | dài nhất 9 | Khớp |
| sex | character varying | VARCHAR(10) | dài nhất 6 | Khớp |
| fulldate | date | birth_date DATE, tính customer_age | 1938-01-07 đến 2002-12-11 | Khớp |
| city | character varying | VARCHAR(100) | dài nhất 14 | Khớp |
| state | character varying | VARCHAR(10) | dài nhất 2 | Khớp |
| district_id | integer | fct_crm_support.district_id INT | 1 đến 77 | Khớp |

### stg_disposition

| Cột staging | Kiểu thực tế | Thiết kế dùng cho | Dữ liệu | Kết luận |
|---|---|---|---|---|
| disp_id | character varying | nối sang stg_card | dài nhất 9 | Khớp |
| client_id | character varying | FK client_id VARCHAR(20) | dài nhất 9 | Khớp |
| account_id | character varying | nối tài khoản | dài nhất 9 | Khớp |

### stg_card

| Cột staging | Kiểu thực tế | Thiết kế dùng cho | Dữ liệu | Kết luận |
|---|---|---|---|---|
| disp_id | character varying | nối sang stg_disposition | dài nhất 9 | Khớp |
| type | character varying | card_type VARCHAR(30) | dài nhất 14 | Khớp |
| date | date | card_issued_date DATE | 2013-11-07 đến 2018-12-29 | Khớp |

### stg_loan

| Cột staging | Kiểu thực tế | Thiết kế dùng cho | Dữ liệu | Kết luận |
|---|---|---|---|---|
| loan_id | character varying(20) | VARCHAR(20) | dài nhất 4 | Khớp |
| account_id | character varying | nối tài khoản, giao dịch | dài nhất 9 | Khớp |
| amount | integer | DECIMAL(14,2) | 4980 đến 590820 | Khác kiểu (INTEGER → DECIMAL), ép an toàn |
| duration | integer | duration_months INT, duration_years DECIMAL(4,1) | 12 đến 60 | Khớp với INT; `duration_years` phải chia cho 12.0 |
| payments | integer | monthly_payment DECIMAL(12,2) | 304 đến 9910 | Khác kiểu (INTEGER → DECIMAL), ép an toàn |
| district_id | integer | FK district_id INT | 1 đến 70 | Khớp |
| purpose | character varying | VARCHAR(50) | dài nhất 18 | Khớp |
| date | date | funded_date DATE, mốc snapshot | 2013-07-05 đến 2018-12-08 | Khớp |

### stg_trans

| Cột staging | Kiểu thực tế | Thiết kế dùng cho | Dữ liệu | Kết luận |
|---|---|---|---|---|
| trans_id | character varying | VARCHAR(20) | dài nhất 9 | Khớp |
| account_id | character varying | VARCHAR(20) | dài nhất 9 | Khớp |
| type | character varying | VARCHAR(20) | dài nhất 6 | Khớp |
| operation | character varying | VARCHAR(50) | dài nhất 28 | Khớp |
| k_symbol | character varying | VARCHAR(50) | dài nhất 20 | Khớp |
| bank | character varying | bank_counterparty VARCHAR(50) | dài nhất 29 | Khớp |
| amount | numeric(12,2) | DECIMAL(12,2) | 0.00 đến 87400.00 | Khớp |
| balance | numeric(12,2) | DECIMAL(12,2) | -41125.70 đến 209637.00 | Khớp |
| date | date | date_key INT, customer_age | 2013-01-01 đến 2018-12-31 | Khớp |
| order_id | integer | FK order_id INT | 29401 đến 46338, 848.038 NULL | Khớp |

### stg_order

| Cột staging | Kiểu thực tế | Thiết kế dùng cho | Dữ liệu | Kết luận |
|---|---|---|---|---|
| order_id | integer | INT | 29401 đến 46338 | Khớp |
| account_id | character varying | VARCHAR(20) | dài nhất 9 | Khớp |
| bank_to | character varying | VARCHAR(40) | dài nhất 29 | Khớp |
| account_to | character varying | VARCHAR(8) | dài nhất 8 | Khớp |
| amount | numeric(12,2) | DECIMAL(12,2) | 1.00 đến 14882.00 | Khớp |
| k_symbol | character varying | VARCHAR(30) | dài nhất 17 | Khớp |
| first_exec_date | date | DATE | 2013-02-07 đến 2018-12-12, 41 NULL | Khớp |
| last_exec_date | date | DATE | 2014-06-12 đến 2018-12-14, 41 NULL | Khớp |
| n_exec | bigint | INT | 0 đến 71 | Khác kiểu (BIGINT → INT), ép an toàn |
| is_active | boolean | BOOLEAN |  | Khớp |

### stg_crm_events

| Cột staging | Kiểu thực tế | Thiết kế dùng cho | Dữ liệu | Kết luận |
|---|---|---|---|---|
| complaint_id | character varying | VARCHAR(20) | dài nhất 9 | Khớp |
| client_id | character varying | VARCHAR(20) | dài nhất 9 | Khớp |
| date_received | date | date_received_key INT | 2011-12-01 đến 2017-04-08 | Khớp |
| date_sent_to_company | date | date_sent_key INT | 2011-12-01 đến 2017-04-10 | Khớp |
| product | character varying | VARCHAR(50) | dài nhất 23 | Khớp |
| sub_product | character varying | VARCHAR(80) | dài nhất 34 | Khớp |
| issue | character varying | VARCHAR(150) | dài nhất 40 | Khớp |
| submitted_via | character varying | VARCHAR(30) | dài nhất 11 | Khớp |
| company_response_to_consumer | character varying | company_response VARCHAR(80) | dài nhất 31 | Khớp |
| timely_response | character varying | VARCHAR(10), cờ is_timely_response | dài nhất 3 | Khớp |
| consumer_disputed | character varying | VARCHAR(10), cờ is_consumer_disputed | dài nhất 7 | Khớp |

### stg_call_center

| Cột staging | Kiểu thực tế | Thiết kế dùng cho | Dữ liệu | Kết luận |
|---|---|---|---|---|
| complaint_id | character varying | nối với stg_crm_events | dài nhất 9 | Khớp |
| call_id | integer | INT | 30075 đến 40534 | Khớp |
| priority | integer | call_priority SMALLINT | 0 đến 2 | Khác kiểu (INTEGER → SMALLINT), ép an toàn |
| server | character varying | call_agent VARCHAR(50) | dài nhất 7 | Khớp |
| ser_time | time without time zone | call_handle_seconds INT (EXTRACT EPOCH) | 00:00:00 đến 00:28:59 | Khớp |

### stg_luxury_loan

| Cột staging | Kiểu thực tế | Thiết kế dùng cho | Dữ liệu | Kết luận |
|---|---|---|---|---|
| loan_id | character varying | VARCHAR(20) | dài nhất 9 | Khớp |
| luxury_customer_id | character varying | VARCHAR(20) | dài nhất 9 | Khớp |
| employment_length | integer | SMALLINT, employment_group | 1 đến 18 | Khác kiểu (INTEGER → SMALLINT), ép an toàn |
| purpose | character varying | VARCHAR(50) | dài nhất 19 | Khớp |
| funded_amount | numeric(14,2) | DECIMAL(14,2), ltv | 440000.00 đến 12500000.00 | Khớp |
| funded_date | date | date_key INT | 2012-01-01 đến 2018-12-27 | Khớp |
| duration_years | integer | DECIMAL(4,1), duration_months INT | 10 đến 30 | Khác kiểu (INTEGER → DECIMAL), ép an toàn |
| interest_rate | double precision | DECIMAL(8,6) | 0.02648 đến 0.04828 | Khác kiểu (DOUBLE → DECIMAL), ép không mất chữ số |
| payments | numeric(14,2) | monthly_payment DECIMAL(12,2) | 1962.17 đến 118680.52 | Khớp |
| total_past_payments | bigint | past_payments_count INT | 0 đến 83 | Khác kiểu (BIGINT → INT), ép an toàn |
| loan_balance | numeric(14,2) | remaining_balance DECIMAL(14,2) | 299572.17 đến 9774922.77 | Khớp |
| property_value | numeric(14,2) | mẫu số của ltv | 473200.00 đến 12683800.00 | Khớp |

`stg_loan.loan_id` đúng là VARCHAR(20) như mục A2. Khóa `loan_snapshot_key` (`<loan_id>_<date_key>`) dài nhất hiện là 13 ký tự, vừa VARCHAR(30).

### Kiểm tra khóa và grain

| Điều kiện | Số trường hợp vi phạm |
|---|---:|
| Mỗi tài khoản nhiều nhất 1 thẻ (dim_account giữ 1 dòng/tài khoản) | 0 |
| Mỗi tài khoản nhiều nhất 1 dòng disposition (fact không bị nhân dòng) | 0 |
| stg_district.district_id không trùng, không NULL | 0 |
| stg_client.client_id không trùng, không NULL | 0 |
| stg_account.account_id không trùng, không NULL | 0 |
| stg_loan.loan_id không trùng, không NULL | 0 |
| stg_order.order_id không trùng, không NULL | 0 |
| stg_trans.trans_id không trùng, không NULL | 0 |
| stg_crm_events.complaint_id không trùng, không NULL | 0 |
| stg_luxury_loan.loan_id không trùng, không NULL | 0 |
| stg_luxury_loan.luxury_customer_id không trùng, không NULL | 0 |

### Lưu ý khi viết model ở giai đoạn 2

Các điểm dưới đây không lệch đặc tả, nhưng viết SQL không để ý thì ra kết quả sai.

- `customer_age`: PostgreSQL làm tròn khi ép số thập phân sang INT. Đặc tả yêu cầu lấy phần nguyên nên phải dùng `FLOOR(...)` trước khi ép.
- Ép `::varchar(n)` trong PostgreSQL cắt chuỗi mà không báo lỗi. Hiện không cột nào dài quá thiết kế.
- `amount`, `payments`, `duration` của `stg_loan` là INTEGER. Phép chia giữa hai số nguyên bị mất phần lẻ, nên chia cho `12.0` hoặc ép sang numeric trước.
- `stg_district.district_id` là BIGINT, còn `district_id` ở các bảng khác là INTEGER. Nối được, chỉ cần ép về INT ở `dim_district`.
- Sửa vùng ở `dim_district` là cần thiết: staging đang ghi cả Chicago và Indianapolis thuộc Northeast.

## b. Số dòng 11 bảng staging

| Bảng | Số dòng |
|---|---:|
| stg_district | 77 |
| stg_account | 4.500 |
| stg_client | 4.500 |
| stg_disposition | 4.500 |
| stg_card | 892 |
| stg_loan | 682 |
| stg_trans | 1.056.320 |
| stg_order | 6.130 |
| stg_crm_events | 19.603 |
| stg_call_center | 2.110 |
| stg_luxury_loan | 1.456 |

## c. Tổ hợp (type, operation, k_symbol) trong stg_trans

Dữ liệu có 14 tổ hợp, bảng "Định nghĩa channel_type" có 14 dòng. Tổ hợp thừa (có trong dữ liệu, không có trong đặc tả): 0. Tổ hợp thiếu (có trong đặc tả, không có trong dữ liệu): 0.

| type | operation | k_symbol | channel_type theo đặc tả | Số giao dịch |
|---|---|---|---|---:|
| Credit | Collection from Another Bank | Old Age Pension | Digital & Transfer | 30.338 |
| Credit | Collection from Another Bank | Unknown | Digital & Transfer | 34.888 |
| Credit | Credit in Cash | Unknown | Cash | 156.743 |
| Credit | Interest Credited | Interest Credited | System | 183.114 |
| Debit | Cash Withdrawal | Household | Cash | 2.811 |
| Debit | Cash Withdrawal | Insurance Payment | Cash | 23 |
| Debit | Cash Withdrawal | Payment on Statement | System | 155.832 |
| Debit | Cash Withdrawal | Sanction Interest | System | 1.577 |
| Debit | Cash Withdrawal | Unknown | Cash | 274.675 |
| Debit | Credit Card Withdrawal | Unknown | Card | 8.036 |
| Debit | Remittance to Another Bank | Household | Digital & Transfer | 115.254 |
| Debit | Remittance to Another Bank | Insurance Payment | Digital & Transfer | 18.477 |
| Debit | Remittance to Another Bank | Loan Payment | Digital & Transfer | 13.580 |
| Debit | Remittance to Another Bank | Unknown | Digital & Transfer | 60.972 |
| **Tổng** | | | | **1.056.320** |

## d. Tổ hợp trong stg_crm_events

| Tổ hợp | Thiết kế | Thực tế |
|---|---:|---:|
| (product, sub_product, issue) | 57 | 57 |
| (submitted_via, company_response_to_consumer, timely_response, consumer_disputed) | 136 | 136 |

## e. complaint_id trong stg_call_center

Trong 2.110 cuộc gọi, 0 dòng có `complaint_id` NULL và 0 `complaint_id` bị trùng. Theo mục A2, số cuộc gọi bị bỏ khi dựng `fct_crm_support` hiện là 0.

Cuộc gọi không tìm thấy khiếu nại tương ứng: 0. Ngược lại, 17.493 trong 19.603 khiếu nại không có cuộc gọi, nên fact phải LEFT JOIN từ `stg_crm_events` để giữ đủ dòng.

## f. Khoảng ngày dùng làm date_key

| Cột | Nhỏ nhất | Lớn nhất | NULL | Ngoài 2011–2018 |
|---|---|---|---:|---:|
| stg_trans.date | 2013-01-01 | 2018-12-31 | 0 | 0 |
| stg_luxury_loan.funded_date | 2012-01-01 | 2018-12-27 | 0 | 0 |
| stg_crm_events.date_received | 2011-12-01 | 2017-04-08 | 0 | 0 |
| stg_crm_events.date_sent_to_company | 2011-12-01 | 2017-04-10 | 0 | 0 |
| stg_loan.date | 2013-07-05 | 2018-12-08 | 0 | 0 |

`stg_loan.date` không nằm trong danh sách yêu cầu. Tôi kiểm thêm vì `date_key` của `fct_loans_portfolio` sinh từ cột này (tháng giải ngân đến tối đa 31/12/2018).

## g. Dung lượng database

`pg_size_pretty(pg_database_size(current_database()))` = **151 MB** (158.605.312 byte), đo trước khi tạo kho.

| Bảng staging | Dung lượng (gồm index, TOAST) |
|---|---:|
| stg_trans | 138 MB |
| stg_crm_events | 3232 kB |
| stg_order | 712 kB |
| stg_client | 400 kB |
| stg_account | 344 kB |
| stg_disposition | 312 kB |
| stg_call_center | 232 kB |
| stg_luxury_loan | 232 kB |
| stg_loan | 136 kB |
| stg_card | 72 kB |
| stg_district | 16 kB |

Schema `data_warehouse` chưa tồn tại. Tài khoản đang dùng có quyền tạo schema trong database.

## CẦN TÔI QUYẾT ĐỊNH

Không có. Báo cáo này chỉ kiểm tra cột, kiểu, số dòng, tổ hợp, khóa và khoảng ngày; chưa kiểm tra kết quả của logic tính toán trong phần B (ví dụ `status_code`, `remaining_balance`) vì chưa có model.

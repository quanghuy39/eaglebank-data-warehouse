# ĐẶC TẢ KHO DỮ LIỆU EAGLE NATIONAL BANK (staging → data_warehouse)

File này gồm 2 phần: (A) các quyết định đã chốt ngày 28/11/2026, (B) thiết kế chi tiết từng bảng dim/fact.
Nếu (A) và (B) mâu thuẫn, làm theo (A).

## A. Quyết định đã chốt

### A1. Hạ tầng
- Nguồn: database Neon, schema `staging`, 11 bảng: stg_district, stg_account, stg_client, stg_disposition, stg_card, stg_loan, stg_trans, stg_order, stg_crm_events, stg_call_center, stg_luxury_loan.
- Đích: cùng database Neon, schema `data_warehouse`.
- dbt project đặt ở `kho/dbt_eaglebank/`; `profiles.yml` để trong chính thư mục này, đọc thông tin kết nối bằng `env_var()` từ các biến trong `kho/.env`; không ghi mật khẩu vào file.
- Mỗi lần chạy dbt dựng lại toàn bộ kho (materialized = table, không dùng incremental, không SCD2 – mọi dim là type 1).
- Không dùng package ngoài (không dbt_utils). dim_date sinh bằng `generate_series` của PostgreSQL. Surrogate key INT (trans_type_key, crm_issue_key, crm_channel_key) sinh bằng `ROW_NUMBER()` trên tập tổ hợp duy nhất, sắp xếp theo các cột của tổ hợp.
- dim_trans_type làm bằng seed CSV 14 dòng (bảng "Định nghĩa channel_type").

### A2. Logic
- `stg_loan.loan_id` ở staging đã là VARCHAR(20).
- Giao dịch trả nợ của khoản vay bán lẻ: `k_symbol = 'Loan Payment'`, cùng `account_id` với khoản vay, `date >= stg_loan.date`, `date <=` ngày snapshot.
- "Số tháng từ stg_loan.date tới date_key" = (năm×12 + tháng của date_key) − (năm×12 + tháng của stg_loan.date). Ví dụ vay 15/01/2015 → snapshot 31/01/2015 = 0, 28/02/2015 = 1.
- ltv_bucket: '<80%' (ltv < 0.80), '80-90%' (0.80 ≤ ltv < 0.90), '>90%' (ltv ≥ 0.90), 'Unknown' (ltv NULL).
- expected_statement_fee: Monthly Issuance → 14.60, Weekly Issuance → 30.00, Issuance After Transaction → 100.00, Unknown → NULL.
- FK không có giá trị thì để NULL; không tạo dòng "Unknown"/-1 trong dim.
- fct_crm_support: chỉ dùng cuộc gọi trong stg_call_center có complaint_id khác NULL (cuộc gọi có complaint_id NULL bị bỏ; báo số dòng bị bỏ).
- fct_loans_portfolio: cột khách hàng tên là `client_id` (không phải retail_client_id); loan_snapshot_key VARCHAR(30), dạng `<loan_id>_<date_key>`.
- fct_loans_portfolio không có cột is_latest (đã bỏ 28/11): snapshot cho mọi tháng từ tháng giải ngân tới 12/2018, kể cả sau khi hết hợp đồng (month_on_book giữ bằng duration, các measure giữ nguyên giá trị cuối).
- Không thêm test đối chiếu status_code với stg_loan.status. Giữ nguyên tên total_paid_amount ở cả hai fact khoản vay.

### A3. Kiểm tra (dbt test)
- PK: unique + not_null.
- FK: relationships tới dim tương ứng (FK được phép NULL thì chỉ test relationships).
- Mọi giao dịch trong fct_transactions phải có trans_type_key (not_null).

---

# B. Thiết kế chi tiết

**Thiết kế kho dữ liệu: bảng dim và fact**

*Eagle National Bank · staging → dw · bản nháp ngày 28/11/2026*

Tài liệu mô tả 11 bảng dim và 4 bảng fact của kho dữ liệu, dùng làm đầu vào cho bước dbt chuyển dữ liệu từ schema staging sang schema data_warehouse trên Neon. Mỗi bảng ghi grain, nguồn, và cho từng cột: tên ở tầng kho, kiểu dữ liệu, vai trò (PK, FK, Attribute, Measure) và logic biến đổi.

**Quy ước:** tên bảng có tiền tố stg\_ là bảng ở schema staging; date_key có dạng YYYYMMDD (INT) và nối với dim_date; công thức trong cột logic viết theo tên cột staging.

# Phần 1. Các bảng dim

## 1. dim_date

**Grain:** 1 ngày · 2.922 dòng · từ 2011-01-01 đến 2018-12-31

| **Tên cột (dw)** | **Kiểu dữ liệu** | **Vai trò** | **Nguồn / Logic biến đổi trong dbt**                              |
|------------------|------------------|-------------|-------------------------------------------------------------------|
| date_key         | INT              | PK          | Sinh từ date_spine, dạng YYYYMMDD (vd: 20181231)                  |
| full_date        | DATE             | Attribute   | Ngày đầy đủ (YYYY-MM-DD)                                          |
| year             | SMALLINT         | Attribute   | Năm (2011–2018)                                                   |
| quarter          | SMALLINT         | Attribute   | Quý (1–4)                                                         |
| year_quarter     | VARCHAR(7)       | Attribute   | Chuỗi 'YYYY-Q#' (vd: '2018-Q4')                                   |
| month            | SMALLINT         | Attribute   | Tháng (1–12)                                                      |
| month_name       | VARCHAR(12)      | Attribute   | Tên tháng tiếng Anh (January, …)                                  |
| year_month       | VARCHAR(7)       | Attribute   | Chuỗi 'YYYY-MM' (vd: '2018-12')                                   |
| day              | SMALLINT         | Attribute   | Ngày trong tháng (1–31)                                           |
| day_of_week      | SMALLINT         | Attribute   | Thứ trong tuần (1–7) theo chuẩn ISO: 1 = Thứ Hai, …, 7 = Chủ nhật |
| day_name         | VARCHAR(12)      | Attribute   | Tên thứ tiếng Anh (Monday, …)                                     |
| is_weekend       | BOOLEAN          | Attribute   | true nếu Thứ Bảy hoặc Chủ nhật (day_of_week ∈ {6, 7})             |
| is_month_end     | BOOLEAN          | Attribute   | true nếu là ngày cuối cùng của tháng                              |

## 2. dim_district

**Grain:** 1 quận/thành phố · 77 dòng · từ stg_district

<table>
<colgroup>
<col style="width: 23%" />
<col style="width: 17%" />
<col style="width: 14%" />
<col style="width: 44%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Tên cột (dw)</strong></th>
<th><strong>Kiểu dữ liệu</strong></th>
<th><strong>Vai trò</strong></th>
<th><strong>Nguồn / Logic biến đổi trong dbt</strong></th>
</tr>
</thead>
<tbody>
<tr class="odd">
<td>district_id</td>
<td>INT</td>
<td>PK</td>
<td>stg_district.district_id</td>
</tr>
<tr class="even">
<td>city</td>
<td>VARCHAR(100)</td>
<td>Attribute</td>
<td>stg_district.city</td>
</tr>
<tr class="odd">
<td>state_name</td>
<td>VARCHAR(100)</td>
<td>Attribute</td>
<td>stg_district.state_name</td>
</tr>
<tr class="even">
<td>state_abbrev</td>
<td>VARCHAR(10)</td>
<td>Attribute</td>
<td>stg_district.state_abbrev</td>
</tr>
<tr class="odd">
<td>region</td>
<td>VARCHAR(50)</td>
<td>Attribute</td>
<td><p>Sửa lỗi vùng của hai thành phố:</p>
<p>CASE WHEN city IN ('Indianapolis', 'Chicago') THEN 'Midwest' ELSE region END</p></td>
</tr>
<tr class="even">
<td>division</td>
<td>VARCHAR(50)</td>
<td>Attribute</td>
<td>stg_district.division</td>
</tr>
</tbody>
</table>

## 3. dim_retail_customer

**Grain:** 1 khách hàng bán lẻ · từ stg_client

| **Tên cột (dw)** | **Kiểu dữ liệu** | **Vai trò** | **Nguồn / Logic biến đổi trong dbt**                                     |
|------------------|------------------|-------------|--------------------------------------------------------------------------|
| client_id        | VARCHAR(20)      | PK          | stg_client.client_id (C00000001, …)                                      |
| sex              | VARCHAR(10)      | Attribute   | stg_client.sex (Male, Female, Unknown)                                   |
| birth_date       | DATE             | Attribute   | stg_client.fulldate                                                      |
| city             | VARCHAR(100)     | Attribute   | stg_client.city                                                          |
| state            | VARCHAR(10)      | Attribute   | stg_client.state                                                         |
| has_loan         | BOOLEAN          | Attribute   | Cờ suy ra: khách hàng có khoản vay bán lẻ (stg_loan qua stg_disposition) |
| has_card         | BOOLEAN          | Attribute   | Cờ suy ra: khách hàng có thẻ (stg_card qua stg_disposition)              |

## 4. dim_luxury_customer

**Grain:** 1 khách hàng vay cao cấp · 1.456 dòng · từ stg_luxury_loan

| **Tên cột (dw)**   | **Kiểu dữ liệu** | **Vai trò** | **Nguồn / Logic biến đổi trong dbt**                      |
|--------------------|------------------|-------------|-----------------------------------------------------------|
| luxury_customer_id | VARCHAR(20)      | PK          | stg_luxury_loan.luxury_customer_id (LC0000076, …)         |
| employment_length  | SMALLINT         | Attribute   | stg_luxury_loan.employment_length (số năm công tác: 1–18) |
| employment_group   | VARCHAR(20)      | Attribute   | Phân nhóm thâm niên: 1-3 yrs, 4-9 yrs, 10+ yrs, Unknown   |

## 5. dim_account

**Grain:** 1 tài khoản · 4.500 dòng · gộp phẳng thông tin thẻ và địa bàn, không nối tới dim khác

| **Tên cột (dw)**           | **Kiểu dữ liệu** | **Vai trò** | **Nguồn / Logic biến đổi trong dbt**                                                            |
|----------------------------|------------------|-------------|-------------------------------------------------------------------------------------------------|
| account_id                 | VARCHAR(20)      | PK          | stg_account.account_id                                                                          |
| statement_frequency        | VARCHAR(40)      | Attribute   | stg_account.frequency                                                                           |
| expected_statement_fee     | DECIMAL(10,2)    | Attribute   | Monthly Issuance → 14.60; Weekly Issuance → 30.00; Issuance After Transaction → 100.00; Unknown → NULL                                 |
| created_date               | DATE             | Attribute   | stg_account.created_date                                                                        |
| account_tenure_months_2018 | INT              | Attribute   | Số tháng từ created_date đến 2018-12-31                                                         |
| card_type                  | VARCHAR(30)      | Attribute   | Loại thẻ (VISA Standard / Signature / Infinite; 'No Card' nếu không có thẻ). Gộp phẳng dim_card |
| card_issued_date           | DATE             | Attribute   | Ngày phát hành thẻ, từ stg_card.date (NULL nếu không có thẻ)                                    |
| has_retail_loan            | BOOLEAN          | Attribute   | true nếu account_id tồn tại trong stg_loan                                                      |
| active_orders_count        | INT              | Attribute   | Số lệnh chi có is_active = true của tài khoản trong stg_order                                   |

## 6. dim_trans_type

**Grain:** 1 tổ hợp (type, operation, k_symbol) · 14 dòng · từ stg_trans

| **Tên cột (dw)** | **Kiểu dữ liệu** | **Vai trò** | **Nguồn / Logic biến đổi trong dbt**                                                                          |
|------------------|------------------|-------------|---------------------------------------------------------------------------------------------------------------|
| trans_type_key   | INT              | PK          | Surrogate key sinh từ tổ hợp duy nhất (type, operation, k_symbol)                                             |
| type             | VARCHAR(20)      | Attribute   | stg_trans.type (Credit, Debit, Unknown)                                                                       |
| operation        | VARCHAR(50)      | Attribute   | stg_trans.operation                                                                                           |
| k_symbol         | VARCHAR(50)      | Attribute   | stg_trans.k_symbol                                                                                            |
| channel_type     | VARCHAR(20)      | Attribute   | Cash (nộp/rút tiền mặt, trừ phí/phạt), Digital & Transfer, Card, System. Ánh xạ theo bảng định nghĩa bên dưới |

**Định nghĩa channel_type**

| **channel_type**   | **operation**                | **type** | **k_symbol**         |
|--------------------|------------------------------|----------|----------------------|
| Cash               | Cash Withdrawal              | Debit    | Unknown              |
| Cash               | Cash Withdrawal              | Debit    | Household            |
| Cash               | Cash Withdrawal              | Debit    | Insurance Payment    |
| Cash               | Credit in Cash               | Credit   | Unknown              |
| Digital & Transfer | Remittance to Another Bank   | Debit    | Household            |
| Digital & Transfer | Remittance to Another Bank   | Debit    | Unknown              |
| Digital & Transfer | Remittance to Another Bank   | Debit    | Insurance Payment    |
| Digital & Transfer | Remittance to Another Bank   | Debit    | Loan Payment         |
| Digital & Transfer | Collection from Another Bank | Credit   | Unknown              |
| Digital & Transfer | Collection from Another Bank | Credit   | Old Age Pension      |
| Card               | Credit Card Withdrawal       | Debit    | Unknown              |
| System             | Interest Credited            | Credit   | Interest Credited    |
| System             | Cash Withdrawal              | Debit    | Payment on Statement |
| System             | Cash Withdrawal              | Debit    | Sanction Interest    |

***Ghi chú:** bảng gồm đúng 14 tổ hợp có trong stg_trans; có thể dùng làm seed trong dbt.*

## 7. dim_loan

**Grain:** 1 khoản vay bán lẻ · từ stg_loan

| **Tên cột (dw)** | **Kiểu dữ liệu** | **Vai trò** | **Nguồn / Logic biến đổi trong dbt** |
|------------------|------------------|-------------|--------------------------------------|
| loan_id          | VARCHAR(20)      | PK          | Lấy thẳng mã gốc (stg_loan.loan_id)  |
| purpose          | VARCHAR(50)      | Attribute   | stg_loan.purpose                     |
| amount           | DECIMAL(14,2)    | Attribute   | stg_loan.amount                      |
| funded_date      | DATE             | Attribute   | stg_loan.date                        |
| duration_months  | INT              | Attribute   | stg_loan.duration                    |
| monthly_payment  | DECIMAL(12,2)    | Attribute   | stg_loan.payments                    |
| duration_years   | DECIMAL(4,1)     | Attribute   | duration / 12.0                      |

## 8. dim_crm_issue

**Grain:** 1 tổ hợp (product, sub_product, issue) · 57 dòng · từ stg_crm_events

| **Tên cột (dw)** | **Kiểu dữ liệu** | **Vai trò** | **Nguồn / Logic biến đổi trong dbt**                                                           |
|------------------|------------------|-------------|------------------------------------------------------------------------------------------------|
| crm_issue_key    | INT              | PK          | Surrogate key sinh từ tổ hợp duy nhất (product, sub_product, issue)                            |
| product          | VARCHAR(50)      | Attribute   | stg_crm_events.product (Bank account or service, Credit card, Unknown)                         |
| sub_product      | VARCHAR(80)      | Attribute   | stg_crm_events.sub_product (Checking account, Savings account, (CD) Certificate of deposit, …) |
| issue            | VARCHAR(150)     | Attribute   | stg_crm_events.issue (Deposits and withdrawals, Account opening, closing, or management, …)    |

## 9. dim_crm_channel

**Grain:** 1 tổ hợp kênh tiếp nhận và phản hồi · 136 dòng · từ stg_crm_events

| **Tên cột (dw)**  | **Kiểu dữ liệu** | **Vai trò** | **Nguồn / Logic biến đổi trong dbt**                                                                                    |
|-------------------|------------------|-------------|-------------------------------------------------------------------------------------------------------------------------|
| crm_channel_key   | INT              | PK          | Surrogate key sinh từ tổ hợp duy nhất (submitted_via, company_response_to_consumer, timely_response, consumer_disputed) |
| submitted_via     | VARCHAR(30)      | Attribute   | stg_crm_events.submitted_via (Web, Phone, Email, Referral, Postal mail, Fax, Unknown)                                   |
| company_response  | VARCHAR(80)      | Attribute   | stg_crm_events.company_response_to_consumer (Closed with explanation, Closed with monetary relief, …)                   |
| timely_response   | VARCHAR(10)      | Attribute   | stg_crm_events.timely_response (Yes, No, Unknown)                                                                       |
| consumer_disputed | VARCHAR(10)      | Attribute   | stg_crm_events.consumer_disputed (Yes, No, Unknown)                                                                     |

## 10. dim_order

**Grain:** 1 lệnh chi định kỳ · giữ nguyên cấu trúc stg_order

| **Tên cột (dw)** | **Kiểu dữ liệu** | **Vai trò** | **Nguồn / Logic biến đổi trong dbt**                                                                      |
|------------------|------------------|-------------|-----------------------------------------------------------------------------------------------------------|
| order_id         | INT              | PK          | stg_order.order_id                                                                                        |
| account_id       | VARCHAR(20)      | Attribute   | stg_order.account_id                                                                                      |
| bank_to          | VARCHAR(40)      | Attribute   | stg_order.bank_to: tên ngân hàng nhận (đã ánh xạ từ mã 2 chữ cái ở staging, như stg_trans.bank)           |
| account_to       | VARCHAR(8)       | Attribute   | stg_order.account_to: số tài khoản nhận, đủ 8 chữ số                                                      |
| amount           | DECIMAL(12,2)    | Attribute   | stg_order.amount                                                                                          |
| k_symbol         | VARCHAR(30)      | Attribute   | stg_order.k_symbol (Household, Loan Payment, Insurance Payment, Unknown; đã bỏ Leasing Payment ở staging) |
| first_exec_date  | DATE             | Attribute   | stg_order.first_exec_date: ngày thực hiện đầu tiên của lệnh                                               |
| last_exec_date   | DATE             | Attribute   | stg_order.last_exec_date: ngày thực hiện gần nhất của lệnh                                                |
| n_exec           | INT              | Attribute   | stg_order.n_exec: số lần thực hiện; 0 nếu chưa thực hiện lần nào                                          |
| is_active        | BOOLEAN          | Attribute   | stg_order.is_active: true nếu lệnh có giao dịch trong tháng 12/2018                                       |

## 11. dim_luxury_loan

**Grain:** 1 khoản vay cao cấp · 1.456 dòng · từ stg_luxury_loan

<table>
<colgroup>
<col style="width: 23%" />
<col style="width: 17%" />
<col style="width: 14%" />
<col style="width: 44%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Tên cột (dw)</strong></th>
<th><strong>Kiểu dữ liệu</strong></th>
<th><strong>Vai trò</strong></th>
<th><strong>Nguồn / Logic biến đổi trong dbt</strong></th>
</tr>
</thead>
<tbody>
<tr class="odd">
<td>loan_id</td>
<td>VARCHAR(20)</td>
<td>PK</td>
<td>Lấy thẳng mã gốc (stg_luxury_loan.loan_id)</td>
</tr>
<tr class="even">
<td>purpose</td>
<td>VARCHAR(50)</td>
<td>Attribute</td>
<td>stg_luxury_loan.purpose (investment property, home, commercial property, boat, plane)</td>
</tr>
<tr class="odd">
<td>duration_months</td>
<td>INT</td>
<td>Attribute</td>
<td>duration_years * 12</td>
</tr>
<tr class="even">
<td>monthly_payment</td>
<td>DECIMAL(12,2)</td>
<td>Attribute</td>
<td>stg_luxury_loan.payments</td>
</tr>
<tr class="odd">
<td>duration_years</td>
<td>DECIMAL(4,1)</td>
<td>Attribute</td>
<td>stg_luxury_loan.duration_years</td>
</tr>
<tr class="even">
<td>interest_rate</td>
<td>DECIMAL(8,6)</td>
<td>Attribute</td>
<td>stg_luxury_loan.interest_rate (lãi suất dạng thập phân, vd: 0.033590)</td>
</tr>
<tr class="odd">
<td>ltv_bucket</td>
<td>VARCHAR(25)</td>
<td>Attribute</td>
<td><p>Phân nhóm ltv = funded_amount / NULLIF(property_value, 0):</p>
<p>'&lt;80%' nếu ltv &lt; 0.80</p>
<p>'80-90%' nếu 0.80 ≤ ltv &lt; 0.90</p>
<p>'&gt;90%' nếu ltv ≥ 0.90</p>
<p>'Unknown' nếu ltv IS NULL</p></td>
</tr>
</tbody>
</table>

# Phần 2. Các bảng fact

## 1. fct_transactions

**Grain:** 1 giao dịch · từ stg_trans

| **Tên cột (dw)**  | **Kiểu dữ liệu** | **Vai trò** | **Nguồn / Logic biến đổi trong dbt**                                |
|-------------------|------------------|-------------|---------------------------------------------------------------------|
| trans_id          | VARCHAR(20)      | PK          | stg_trans.trans_id                                                  |
| date_key          | INT              | FK          | TO_CHAR(stg_trans.date, 'YYYYMMDD')::INT → dim_date                 |
| account_id        | VARCHAR(20)      | FK          | stg_trans.account_id → dim_account                                  |
| client_id         | VARCHAR(20)      | FK          | stg_disposition.client_id theo account_id → dim_retail_customer     |
| district_id       | INT              | FK          | stg_account.district_id → dim_district                              |
| trans_type_key    | INT              | FK          | Tra dim_trans_type theo (type, operation, k_symbol)                 |
| order_id          | INT              | FK          | stg_trans.order_id → dim_order                                      |
| bank_counterparty | VARCHAR(50)      | Attribute   | stg_trans.bank                                                      |
| amount            | DECIMAL(12,2)    | Measure     | stg_trans.amount                                                    |
| balance           | DECIMAL(12,2)    | Measure     | stg_trans.balance (bán cộng dồn: đặt Don't Summarize trên Power BI) |
| customer_age      | INT              | Attribute   | (stg_trans.date − stg_client.fulldate) / 365.25, lấy phần nguyên    |

## 2. fct_loans_portfolio

**Grain:** 1 khoản vay bán lẻ × 1 tháng (snapshot cuối tháng), từ tháng của stg_loan.date tới tháng 12/2018; khoản vay đã hết hợp đồng vẫn có snapshot ở các tháng sau đó

<table>
<colgroup>
<col style="width: 23%" />
<col style="width: 17%" />
<col style="width: 14%" />
<col style="width: 44%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Tên cột (dw)</strong></th>
<th><strong>Kiểu dữ liệu</strong></th>
<th><strong>Vai trò</strong></th>
<th><strong>Nguồn / Logic biến đổi trong dbt</strong></th>
</tr>
</thead>
<tbody>
<tr class="odd">
<td>loan_snapshot_key</td>
<td>VARCHAR(30)</td>
<td>PK</td>
<td>Khóa ghép từ mỗi cặp (loan_id, date_key)</td>
</tr>
<tr class="even">
<td>loan_id</td>
<td>VARCHAR(20)</td>
<td>FK</td>
<td>stg_loan.loan_id → dim_loan</td>
</tr>
<tr class="odd">
<td>date_key</td>
<td>INT</td>
<td>FK</td>
<td>Ngày cuối tháng của kỳ snapshot, dạng YYYYMMDD → dim_date</td>
</tr>
<tr class="even">
<td>client_id</td>
<td>VARCHAR(20)</td>
<td>FK</td>
<td>stg_disposition.client_id theo stg_loan.account_id → dim_retail_customer</td>
</tr>
<tr class="odd">
<td>district_id</td>
<td>INT</td>
<td>FK</td>
<td>stg_loan.district_id → dim_district</td>
</tr>
<tr class="even">
<td>month_on_book</td>
<td>INT</td>
<td>Measure</td>
<td><p>LEAST(số tháng từ stg_loan.date tới date_key, stg_loan.duration)</p>
<p>Nếu còn trong thời hạn thì lấy số tháng từ stg_loan.date tới date_key; nếu quá thời hạn thì lấy duration.</p></td>
</tr>
<tr class="odd">
<td>past_payments_count</td>
<td>INT</td>
<td>Measure</td>
<td>Số giao dịch trả nợ thực tế: COUNT(stg_trans) có k_symbol = 'Loan Payment', cùng account_id với stg_loan.account_id, stg_trans.date ≥ stg_loan.date và stg_trans.date ≤ dim_date.full_date (ứng với date_key)</td>
</tr>
<tr class="even">
<td>needed_payment_amount</td>
<td>DECIMAL(14,2)</td>
<td>Measure</td>
<td>Số tiền cần phải trả: stg_loan.payments * month_on_book</td>
</tr>
<tr class="odd">
<td>total_paid_amount</td>
<td>DECIMAL(14,2)</td>
<td>Measure</td>
<td>Tổng số tiền đã trả: SUM(stg_trans.amount) của các giao dịch Loan Payment (cùng điều kiện lọc như past_payments_count) tới dim_date.full_date ứng với date_key</td>
</tr>
<tr class="even">
<td>status_code</td>
<td>VARCHAR(20)</td>
<td>Attribute</td>
<td><p>Trạng thái khoản vay tại date_key, cùng ý nghĩa với stg_loan.status (A/B/C/D):</p>
<p>A: hết hợp đồng, trả đủ · B: hết hợp đồng, trả thiếu</p>
<p>C: đang trong hợp đồng, trả đủ · D: đang trong hợp đồng, trả thiếu</p>
<p>A nếu month_on_book ≥ stg_loan.duration và total_paid_amount + 50 ≥ stg_loan.amount</p>
<p>B nếu month_on_book ≥ stg_loan.duration và total_paid_amount + 50 &lt; stg_loan.amount</p>
<p>C nếu month_on_book &lt; stg_loan.duration và total_paid_amount + 50 ≥ needed_payment_amount</p>
<p>D nếu month_on_book &lt; stg_loan.duration và total_paid_amount + 50 &lt; needed_payment_amount</p></td>
</tr>
<tr class="odd">
<td>remaining_balance</td>
<td>DECIMAL(14,2)</td>
<td>Measure</td>
<td><p>Số tiền còn phải trả:</p>
<p>= 0 nếu total_paid_amount + 50 ≥ stg_loan.amount</p>
<p>ngược lại = stg_loan.amount − total_paid_amount</p></td>
</tr>
<tr class="even">
<td>repayment_progress_pct</td>
<td>DECIMAL(6,4)</td>
<td>Measure</td>
<td>(stg_loan.amount − remaining_balance) / NULLIF(stg_loan.amount, 0)</td>
</tr>
<tr class="odd">
<td>customer_age</td>
<td>INT</td>
<td>Attribute</td>
<td>(dim_date.full_date ứng với date_key − stg_client.fulldate) / 365.25, lấy phần nguyên</td>
</tr>
</tbody>
</table>

***Ghi chú:** các measure của bảng là số lũy kế tới date_key; báo cáo tổng hợp phải lọc đúng một kỳ snapshot (một date_key, ví dụ 20181231 cho tình trạng cuối kỳ) để mỗi khoản vay chỉ tính một lần.*

## 3. fct_luxury_loans

**Grain:** 1 khoản vay cao cấp · từ stg_luxury_loan

| **Tên cột (dw)**       | **Kiểu dữ liệu** | **Vai trò** | **Nguồn / Logic biến đổi trong dbt**                                                      |
|------------------------|------------------|-------------|-------------------------------------------------------------------------------------------|
| loan_id                | VARCHAR(20)      | PK, FK      | stg_luxury_loan.loan_id → dim_luxury_loan                                                 |
| date_key               | INT              | FK          | Ngày cấp vốn: TO_CHAR(stg_luxury_loan.funded_date, 'YYYYMMDD')::INT → dim_date            |
| luxury_customer_id     | VARCHAR(20)      | FK          | stg_luxury_loan.luxury_customer_id (LC0000076, …) → dim_luxury_customer                   |
| funded_amount          | DECIMAL(14,2)    | Measure     | stg_luxury_loan.funded_amount (số tiền giải ngân gốc)                                     |
| past_payments_count    | INT              | Measure     | stg_luxury_loan.total_past_payments (số kỳ đã thanh toán)                                 |
| total_paid_amount      | DECIMAL(14,2)    | Measure     | funded_amount − loan_balance                                                              |
| remaining_balance      | DECIMAL(14,2)    | Measure     | stg_luxury_loan.loan_balance (đã tính lại ở staging)                                      |
| repayment_progress_pct | DECIMAL(6,4)     | Measure     | (funded_amount − remaining_balance) / NULLIF(funded_amount, 0) (tỷ lệ hoàn trả khoản vay) |

## 4. fct_crm_support

**Grain:** 1 hồ sơ khiếu nại · từ stg_crm_events kết hợp stg_call_center

| **Tên cột (dw)**     | **Kiểu dữ liệu** | **Vai trò**          | **Nguồn / Logic biến đổi trong dbt**                                                           |
|----------------------|------------------|----------------------|------------------------------------------------------------------------------------------------|
| complaint_id         | VARCHAR(20)      | PK                   | stg_crm_events.complaint_id (nối 1-1 không mất dòng với stg_call_center)                       |
| date_received_key    | INT              | FK                   | stg_crm_events.date_received → dim_date (quan hệ Active)                                       |
| date_sent_key        | INT              | FK                   | stg_crm_events.date_sent_to_company → dim_date (quan hệ Inactive)                              |
| client_id            | VARCHAR(20)      | FK                   | stg_crm_events.client_id → dim_retail_customer                                                 |
| district_id          | INT              | FK                   | Tra từ stg_client.district_id → dim_district                                                   |
| crm_issue_key        | INT              | FK                   | Tra dim_crm_issue theo (product, sub_product, issue)                                           |
| crm_channel_key      | INT              | FK                   | Tra dim_crm_channel theo (submitted_via, company_response, timely_response, consumer_disputed) |
| call_id              | INT              | Attribute (Nullable) | stg_call_center.call_id                                                                        |
| call_priority        | SMALLINT         | Attribute (Nullable) | stg_call_center.priority (0, 1, 2)                                                             |
| call_agent           | VARCHAR(50)      | Attribute (Nullable) | stg_call_center.server                                                                         |
| is_timely_response   | SMALLINT         | Measure (Flag)       | 1 nếu timely_response = 'Yes', ngược lại 0                                                     |
| is_consumer_disputed | SMALLINT         | Measure (Flag)       | 1 nếu consumer_disputed = 'Yes', ngược lại 0                                                   |
| has_call_log         | SMALLINT         | Measure (Flag)       | 1 nếu call_id IS NOT NULL, ngược lại 0                                                         |
| response_lag_days    | INT              | Measure              | CASE WHEN date_sent \>= date_received THEN (date_sent − date_received) ELSE NULL END           |
| is_date_anomaly      | SMALLINT         | Measure (Flag)       | 1 nếu date_sent_to_company \< date_received, ngược lại 0                                       |
| call_handle_seconds  | INT              | Measure (Nullable)   | EXTRACT(EPOCH FROM ser_time)::INT từ stg_call_center.ser_time                                  |
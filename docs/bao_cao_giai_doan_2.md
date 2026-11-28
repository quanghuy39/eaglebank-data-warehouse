# Báo cáo giai đoạn 2: seed và 11 bảng dim

Ngày chạy: 28/11/2026. `.\run_dbt.ps1 build` tạo 1 seed và 11 bảng dim trong schema `data_warehouse`, cả 31 test đều đạt, không có cảnh báo. Ngoài test của dbt, tôi đối chiếu bằng truy vấn riêng: 76 cột của 11 bảng đúng tên, thứ tự và kiểu theo phần B; các cột chép hoặc suy ra từ staging không có dòng nào sai. Còn một điểm trong đặc tả cần quyết định (mục cuối). Chưa tạo model fact.

## Kết quả test

| Loại test | Số test | Kết quả |
|---|---:|---|
| unique + not_null trên 11 khóa chính | 22 | Đạt |
| accepted_values: channel_type, ltv_bucket, employment_group, card_type | 4 | Đạt |
| not_null trên 4 cột accepted_values | 4 | Đạt |
| assert_dim_row_counts (số dòng 11 bảng dim) | 1 | Đạt |

Bốn test `not_null` cuối không có trong yêu cầu. Tôi thêm vì `accepted_values` bỏ qua giá trị NULL.

## a. Số dòng

| Bảng | Kỳ vọng | Thực tế | Kết quả |
|---|---:|---:|---|
| dim_date | 2.922 | 2.922 | Khớp |
| dim_district | 77 | 77 | Khớp |
| dim_retail_customer | 4.500 | 4.500 | Khớp |
| dim_luxury_customer | 1.456 | 1.456 | Khớp |
| dim_account | 4.500 | 4.500 | Khớp |
| dim_trans_type | 14 | 14 | Khớp |
| dim_loan | 682 | 682 | Khớp |
| dim_crm_issue | 57 | 57 | Khớp |
| dim_crm_channel | 136 | 136 | Khớp |
| dim_order | 6.130 | 6.130 | Khớp |
| dim_luxury_loan | 1.456 | 1.456 | Khớp |
| seed_trans_type | 14 | 14 | Khớp |

## b. Kiểm tra nhanh

### Vùng của Indianapolis và Chicago

| district_id | city | state_name | region | division |
|---|---|---|---|---|
| 74 | Chicago | Illinois | Midwest | East North Central |
| 5 | Indianapolis | Indiana | Midwest | East North Central |

Cả hai đã mang region Midwest. `division` giữ nguyên East North Central, là phân khu thuộc Midwest.

### ltv_bucket (dim_luxury_loan)

| ltv_bucket | Số khoản vay | Tỷ lệ |
|---|---:|---:|
| >90% | 691 | 47,5% |
| 80-90% | 594 | 40,8% |
| <80% | 171 | 11,7% |

### employment_group (dim_luxury_customer)

| employment_group | Số khách | Tỷ lệ |
|---|---:|---:|
| 10+ yrs | 729 | 50,1% |
| 4-9 yrs | 481 | 33,0% |
| 1-3 yrs | 246 | 16,9% |

### card_type (dim_account)

| card_type | Số tài khoản | Tỷ lệ |
|---|---:|---:|
| No Card | 3.608 | 80,2% |
| VISA Signature | 659 | 14,6% |
| VISA Standard | 145 | 3,2% |
| VISA Infinite | 88 | 2,0% |

### channel_type

| channel_type | Số tổ hợp trong dim_trans_type | Số giao dịch trong stg_trans |
|---|---:|---:|
| Cash | 4 | 434.252 |
| System | 3 | 340.523 |
| Digital & Transfer | 6 | 273.509 |
| Card | 1 | 8.036 |
| **Tổng** | **14** | **1.056.320** |

Cả 1.056.320 giao dịch đều nối được với một dòng của `dim_trans_type`.

### has_loan và has_card (dim_retail_customer)

| Cờ | Kỳ vọng số khách = true | Thực tế |
|---|---:|---:|
| has_loan | 682 | 682 |
| has_card | 892 | 892 |

Hai số đều khớp: mỗi khách có đúng một tài khoản, mỗi tài khoản tối đa một khoản vay và một thẻ.

## c. Dòng mẫu

### dim_account

Ba tài khoản đầu tiên theo `account_id` ứng với ba trường hợp: có thẻ và có vay; có vay, không thẻ; không thẻ, không vay.

| Cột | Dòng 1 | Dòng 2 | Dòng 3 |
|---|---|---|---|
| account_id | A00000097 | A00000002 | A00000001 |
| statement_frequency | Monthly Issuance | Monthly Issuance | Monthly Issuance |
| expected_statement_fee | 14.60 | 14.60 | 14.60 |
| created_date | 2016-05-05 | 2013-02-26 | 2015-03-24 |
| account_tenure_months_2018 | 31 | 70 | 45 |
| card_type | VISA Signature | No Card | No Card |
| card_issued_date | 2018-06-23 | NULL | NULL |
| has_retail_loan | true | true | false |
| active_orders_count | 4 | 1 | 1 |

### dim_date

Ngày đầu bảng, ngày nhuận 29/02/2012 và ngày cuối bảng.

| Cột | Dòng 1 | Dòng 2 | Dòng 3 |
|---|---|---|---|
| date_key | 20110101 | 20120229 | 20181231 |
| full_date | 2011-01-01 | 2012-02-29 | 2018-12-31 |
| year | 2011 | 2012 | 2018 |
| quarter | 1 | 1 | 4 |
| year_quarter | 2011-Q1 | 2012-Q1 | 2018-Q4 |
| month | 1 | 2 | 12 |
| month_name | January | February | December |
| year_month | 2011-01 | 2012-02 | 2018-12 |
| day | 1 | 29 | 31 |
| day_of_week | 6 | 3 | 1 |
| day_name | Saturday | Wednesday | Monday |
| is_weekend | true | false | false |
| is_month_end | false | true | true |

## d. Dung lượng database

Hiện tại **153 MB** (160.841.728 byte). Trước khi tạo kho là 151 MB. Các bảng trong `data_warehouse` chiếm 2160 kB.

| Bảng | Dung lượng |
|---|---:|
| dim_order | 656 kB |
| dim_account | 480 kB |
| dim_retail_customer | 344 kB |
| dim_date | 288 kB |
| dim_luxury_loan | 160 kB |
| dim_luxury_customer | 112 kB |
| dim_loan | 64 kB |
| dim_crm_channel | 16 kB |
| seed_trans_type | 16 kB |
| dim_crm_issue | 8192 bytes |
| dim_district | 8192 bytes |
| dim_trans_type | 8192 bytes |

## e. Cách hoạt động của từng model

### dim_date

`generate_series` sinh mỗi ngày một dòng từ 01/01/2011 đến 31/12/2018, không đọc staging. Các cột năm, quý, tháng, thứ được tách từ ngày bằng `EXTRACT` và `to_char`; tiền tố `FM` bỏ khoảng trắng đệm trong tên tháng và tên thứ. `is_month_end` đúng khi ngày hôm sau thuộc tháng khác.

### dim_district

Lấy thẳng 77 dòng của `stg_district` và ép kiểu. Chỉ có `region` bị sửa: Indianapolis và Chicago được gán Midwest, các thành phố khác giữ nguyên.

### dim_retail_customer

Mỗi khách trong `stg_client` một dòng. Hai CTE lập danh sách khách có khoản vay (nối qua `account_id`) và khách có thẻ (nối qua `disp_id`). LEFT JOIN vào danh sách đó: tìm thấy thì cờ là true.

### dim_luxury_customer

Mỗi dòng của `stg_luxury_loan` ứng với một khách, nên không cần gộp. `employment_group` chia theo số năm công tác bằng `CASE`. Giá trị dưới 1 (hiện không có) sẽ ra NULL và bị test `not_null` chặn.

### dim_account

Bắt đầu từ `stg_account`, rồi LEFT JOIN ba CTE đã gom về mỗi tài khoản một dòng: thẻ, cờ có khoản vay và số lệnh chi đang hoạt động. Tài khoản không có thẻ nhận `No Card`, không có lệnh thì đếm là 0. Số tháng tính theo tháng lịch đến 12/2018, nên tài khoản mở ngày nào trong tháng cũng cho cùng kết quả.

### dim_trans_type

Đọc seed 14 dòng, lấy tổ hợp DISTINCT rồi đánh số `trans_type_key` bằng `ROW_NUMBER()` theo (type, operation, k_symbol). Model không đọc `stg_trans`; nếu sau này xuất hiện tổ hợp mới, phải thêm vào seed, và test `not_null` của `trans_type_key` ở fact sẽ giúp phát hiện.

### dim_loan

Mỗi khoản vay trong `stg_loan` một dòng, đổi tên `date` thành `funded_date`, `duration` thành `duration_months`, `payments` thành `monthly_payment`. `duration_years` chia cho `12.0` để không mất phần lẻ.

### dim_crm_issue

Lấy các tổ hợp DISTINCT (product, sub_product, issue) từ `stg_crm_events` và đánh số theo đúng thứ tự ba cột đó. Fact khiếu nại sẽ nối lại bằng cả ba cột để lấy khóa.

### dim_crm_channel

Cách làm giống `dim_crm_issue`, trên bốn cột về kênh gửi và phản hồi. Cột `company_response_to_consumer` đổi tên thành `company_response`, nên khi viết fact phải nối đúng tên ở hai phía.

### dim_order

Giữ nguyên cấu trúc `stg_order`, chỉ ép kiểu. `n_exec` đổi từ BIGINT sang INT. Lệnh chưa thực hiện lần nào có hai cột ngày là NULL.

### dim_luxury_loan

CTE đầu tính `ltv = funded_amount / property_value`, dùng `NULLIF` để tránh chia cho 0. Câu SELECT ngoài chia `ltv` thành các nhóm và ép kiểu các cột còn lại. `ltv` chỉ dùng để phân nhóm, không lưu vào bảng.

## CẦN TÔI QUYẾT ĐỊNH

**`dim_account` có cần cột địa bàn không?** Dòng grain ở phần B ghi "gộp phẳng thông tin thẻ và địa bàn, không nối tới dim khác", nhưng bảng cột bên dưới chỉ có thông tin thẻ, không có cột nào về địa bàn. Tôi làm theo bảng cột (9 cột). Hai cách xử lý:

1. Giữ nguyên và bỏ chữ "địa bàn" khỏi đặc tả. Phân tích theo địa bàn đi qua `district_id` ở `fct_transactions`.
2. Thêm cột vào `dim_account` (ví dụ `city`, `state_name`, `region` lấy theo `stg_account.district_id`, dùng vùng đã sửa). Cần bạn chốt tên cột và kiểu.

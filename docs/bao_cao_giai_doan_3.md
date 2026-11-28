# Báo cáo giai đoạn 3: 4 bảng fact

Ngày chạy: 28/11/2026. `.\run_dbt.ps1 build` qua ngay lần đầu trong 21,5 giây: 15 bảng, 1 seed và 78 test đều đạt, không có cảnh báo. Database sau build là 270 MB; đỉnh ước tính khi build lại 382 MB, dưới ngưỡng 450 MB. Không phải sửa model dim nào.

## a. Số dòng và kết quả test

| Bảng | Kỳ vọng | Thực tế | Kết quả |
|---|---:|---:|---|
| fct_transactions | 1.056.320 | 1.056.320 | Khớp |
| fct_loans_portfolio | 18.769 | 18.769 | Khớp |
| fct_luxury_loans | 1.456 | 1.456 | Khớp |
| fct_crm_support | 19.603 | 19.603 | Khớp |

Kỳ vọng của `fct_loans_portfolio` tính từ `stg_loan`: tổng số tháng từ tháng giải ngân tới 12/2018 của 682 khoản vay.

| Test của fact | Số test | Kết quả |
|---|---:|---|
| unique + not_null trên 4 khóa chính | 8 | Đạt |
| relationships từ khóa ngoại tới dim | 19 | Đạt |
| not_null trên khóa ngoại bắt buộc | 17 | Đạt |
| assert_fct_row_counts | 1 | Đạt |
| assert_loan_snapshot_201812 (682 dòng, mỗi khoản vay 1 dòng) | 1 | Đạt |
| assert_loan_total_paid_not_decreasing | 1 | Đạt |
| **Tổng test fact** | **47** | **Đạt** |
| Test dim của giai đoạn 2, chạy lại | 31 | Đạt |

`loan_id` của `fct_luxury_loans` vừa là khóa chính vừa là khóa ngoại: 2 test của nó tính ở dòng khóa chính, test `relationships` tính ở dòng thứ hai.

Ngoài test của dbt, tôi tính lại từng fact từ staging bằng truy vấn riêng (`fct_loans_portfolio` tính lại bằng Python): 48 cột đúng tên, thứ tự, kiểu theo phần B và không dòng nào sai giá trị. `fct_transactions` có đúng số dòng của `stg_trans` (1.056.320), nên không phép nối nào làm tăng dòng.

## b. Dung lượng

| Chỉ số | Byte | MB |
|---|---:|---:|
| Database trước build | 160.841.728 | 153,4 |
| Database sau build | 282.714.112 | 269,6 |
| Tăng thêm | 121.872.384 | 116,2 |
| Riêng fct_transactions (pg_total_relation_size) | 117.432.320 | 112,0 |
| **Đỉnh ước tính khi build lại** (hiện tại + fct_transactions) | **400.146.432** | **381,6** |

MB ở đây là 1.048.576 byte, cùng cách tính với `pg_size_pretty`. Đỉnh ước tính thấp hơn ngưỡng 450 MB khoảng 68 MB. Ước tính chưa cộng bản tạm của các bảng khác, vốn nhỏ hơn nhiều.

| Bảng fact | Dung lượng |
|---|---:|
| fct_transactions | 112 MB |
| fct_loans_portfolio | 2136 kB |
| fct_crm_support | 1984 kB |
| fct_luxury_loans | 168 kB |

## c. Thời gian chạy từng model

| Model | Giây |
|---|---:|
| fct_transactions | 4,04 |
| fct_loans_portfolio | 1,13 |
| dim_account | 0,94 |
| dim_crm_issue | 0,86 |
| dim_crm_channel | 0,80 |
| dim_date | 0,78 |
| dim_order | 0,71 |
| dim_retail_customer | 0,69 |
| fct_luxury_loans | 0,65 |
| fct_crm_support | 0,61 |
| dim_loan | 0,57 |
| seed_trans_type | 0,57 |
| dim_luxury_loan | 0,57 |
| dim_district | 0,56 |
| dim_luxury_customer | 0,56 |
| dim_trans_type | 0,55 |

Số liệu từ `run_results.json` của lần build này. Cả lần build (gồm test) mất 21,5 giây; các model chạy song song 4 luồng nên không cộng dồn các dòng trên.

## d. status_code tại 31/12/2018 so với stg_loan.status

Phần này chỉ để tham khảo, không phải test.

| Trạng thái | stg_loan.status | fct tại 20181231 | Chênh |
|---|---:|---:|---:|
| A | 203 | 201 | -2 |
| B | 31 | 33 | +2 |
| C | 403 | 401 | -2 |
| D | 45 | 47 | +2 |
| **Tổng** | **682** | **682** |  |

678/682 khoản vay trùng trạng thái. 4 khoản lệch:

| loan_id | staging | fct | month_on_book | Số lần trả | total_paid_amount | needed_payment_amount | amount |
|---|---|---|---:|---:|---:|---:|---:|
| 5161 | A | B | 24 | 21 | 85.906,80 | 98.184,00 | 98.184 |
| 6995 | A | B | 12 | 9 | 72.123,30 | 96.168,00 | 96.168 |
| 5782 | C | D | 11 | 9 | 47.679,30 | 58.278,00 | 63.576 |
| 6868 | C | D | 2 | 1 | 3.421,50 | 6.844,00 | 82.128 |

Cả 4 khoản có chung một dấu hiệu: những tháng thiếu giao dịch `Loan Payment` lại có giao dịch `Cash Withdrawal`, `k_symbol = 'Unknown'`, đúng ngày 12, số tiền tròn trăm và lệch số trả góp không quá 50.

| loan_id | Trả góp mỗi tháng | Tháng thiếu, có rút tiền mặt | Số tiền rút |
|---|---:|---|---:|
| 5161 | 4.091 | 08/2016, 09/2016, 10/2016 | 4.100 |
| 6995 | 8.014 | 10/2016, 11/2016, 12/2016 | 8.000 |
| 5782 | 5.298 | 07/2018, 08/2018, 09/2018 | 5.300 |
| 6868 | 3.422 | 10/2018, 11/2018 | 3.400 |

Nếu tính thêm các giao dịch này thì cả 4 khoản đạt mức trả đủ. Tôi suy đoán đây là tiền trả nợ không được gắn nhãn trong dữ liệu nguồn, nhưng dữ liệu không chứng minh được điều đó. Model vẫn làm đúng mục A2 (chỉ tính `Loan Payment`).

## e. Dòng mẫu

### fct_transactions

Giao dịch đầu tiên theo `trans_id` của ba trường hợp: thuộc lệnh chi; không thuộc lệnh chi nhưng có ngân hàng đối ứng; không rõ ngân hàng đối ứng.

| Cột | Dòng 1 | Dòng 2 | Dòng 3 |
|---|---|---|---|
| trans_id | T00000058 | T00000005 | T00000001 |
| date_key | 20150905 | 20150413 | 20150324 |
| account_id | A00000001 | A00000001 | A00000001 |
| client_id | C00000001 | C00000001 | C00000001 |
| district_id | 18 | 18 | 18 |
| trans_type_key | 11 | 2 | 3 |
| order_id | 29401 | NULL | NULL |
| bank_counterparty | State Street Corp. | JPMorgan Chase | Unknown |
| amount | 2452.00 | 3679.00 | 1000.00 |
| balance | 19035.30 | 4679.00 | 1000.00 |
| customer_age | 24 | 24 | 24 |

### fct_loans_portfolio

Khoản vay `4959` (giải ngân 05/01/2014, thời hạn 24 tháng): tháng áp chót, tháng hết hạn và tháng đầu tiên sau khi hết hợp đồng.

| Cột | Dòng 1 | Dòng 2 | Dòng 3 |
|---|---|---|---|
| loan_snapshot_key | 4959_20151231 | 4959_20160131 | 4959_20160229 |
| loan_id | 4959 | 4959 | 4959 |
| date_key | 20151231 | 20160131 | 20160229 |
| client_id | C00000002 | C00000002 | C00000002 |
| district_id | 1 | 1 | 1 |
| month_on_book | 23 | 24 | 24 |
| past_payments_count | 24 | 24 | 24 |
| needed_payment_amount | 77579.00 | 80952.00 | 80952.00 |
| total_paid_amount | 80944.80 | 80944.80 | 80944.80 |
| status_code | C | A | A |
| remaining_balance | 0.00 | 0.00 | 0.00 |
| repayment_progress_pct | 1.0000 | 1.0000 | 1.0000 |
| customer_age | 50 | 50 | 51 |

### fct_luxury_loans

Ba khoản vay đầu tiên theo `loan_id`.

| Cột | Dòng 1 | Dòng 2 | Dòng 3 |
|---|---|---|---|
| loan_id | LL0000061 | LL0000063 | LL0000064 |
| date_key | 20170508 | 20140520 | 20130925 |
| luxury_customer_id | LC0000061 | LC0000063 | LC0000064 |
| funded_amount | 1310000.00 | 1860000.00 | 6138000.00 |
| past_payments_count | 19 | 55 | 63 |
| total_paid_amount | 37053.17 | 158541.47 | 598075.83 |
| remaining_balance | 1272946.83 | 1701458.53 | 5539924.17 |
| repayment_progress_pct | 0.0283 | 0.0852 | 0.0974 |

### fct_crm_support

Một khiếu nại có cuộc gọi, một khiếu nại không có cuộc gọi, một khiếu nại có ngày gửi trước ngày nhận.

| Cột | Dòng 1 | Dòng 2 | Dòng 3 |
|---|---|---|---|
| complaint_id | CR0000072 | CR0000140 | CR0002418 |
| date_received_key | 20120521 | 20120521 | 20111202 |
| date_sent_key | 20120618 | 20120522 | 20111201 |
| client_id | C00003714 | C00002330 | C00002404 |
| district_id | 8 | 40 | 27 |
| crm_issue_key | 13 | 45 | 54 |
| crm_channel_key | 29 | 128 | 93 |
| call_id | 40483 | NULL | NULL |
| call_priority | 0 | NULL | NULL |
| call_agent | BASCH | NULL | NULL |
| is_timely_response | 1 | 1 | 1 |
| is_consumer_disputed | 1 | 0 | 0 |
| has_call_log | 1 | 0 | 0 |
| response_lag_days | 28 | 1 | NULL |
| is_date_anomaly | 0 | 0 | 1 |
| call_handle_seconds | 1544 | NULL | NULL |

## f. Cách hoạt động của từng model

### fct_transactions

Mỗi dòng của `stg_trans` thành một dòng fact. Model nối `account_id` sang `stg_disposition` để lấy `client_id`, sang `stg_account` để lấy `district_id`, rồi sang `stg_client` để lấy ngày sinh. `trans_type_key` lấy từ `dim_trans_type` bằng cách khớp đủ ba cột (type, operation, k_symbol). Tuổi bằng số ngày chia 365,25 rồi `FLOOR`. Tất cả là LEFT JOIN, nên giao dịch không tra được khóa vẫn còn trong bảng và bị test `not_null` phát hiện; riêng `order_id` được NULL (848.038 dòng).

### fct_loans_portfolio

`generate_series` nhân mỗi khoản vay thành một dòng cho mỗi tháng tới 12/2018, ngày snapshot là ngày cuối tháng. CTE `payment_to_date` nối mỗi dòng với các giao dịch `Loan Payment` từ ngày giải ngân tới ngày snapshot rồi đếm và cộng; tháng chưa có giao dịch nhận 0. `month_on_book` dừng ở `duration`, từ đó tính số phải trả, trạng thái và số còn nợ với dung sai 50. Sau khi hết hợp đồng các số đo giữ nguyên vì dữ liệu không có giao dịch trả nợ nào sau tháng hết hạn; nếu sau này có, số đã trả sẽ tiếp tục cộng. Tại 31/12/2018 có 234 khoản đã hết hợp đồng (A hoặc B).

### fct_luxury_loans

Model chỉ đọc `stg_luxury_loan`, mỗi khoản vay một dòng, không nối bảng nào. Dư nợ lấy thẳng từ `loan_balance` đã tính ở staging. Số đã trả là `funded_amount - loan_balance`, tức phần gốc đã trả, không gồm lãi. Vì vậy `total_paid_amount` ở đây khác nghĩa với cột cùng tên ở `fct_loans_portfolio`, vốn là tổng tiền giao dịch.

### fct_crm_support

Bắt đầu từ `stg_crm_events` và LEFT JOIN cuộc gọi theo `complaint_id`, nên khiếu nại không có cuộc gọi vẫn giữ lại với các cột cuộc gọi là NULL. Cuộc gọi có `complaint_id` NULL bị lọc trước khi nối (hiện 0 dòng). Hai khóa `crm_issue_key` và `crm_channel_key` tra từ dim theo đủ các cột của tổ hợp. 2.110 khiếu nại có cuộc gọi; 164 khiếu nại có ngày gửi trước ngày nhận nên `response_lag_days` là NULL.

## CẦN TÔI QUYẾT ĐỊNH

Giai đoạn 3 không phát sinh điểm nào: dung lượng đỉnh 382 MB chưa tới 450 MB.

Còn một điểm từ giai đoạn 2 chưa chốt: phần B ghi `dim_account` "gộp phẳng thông tin thẻ và địa bàn" nhưng bảng cột không có cột địa bàn. Bảng hiện làm theo bảng cột.

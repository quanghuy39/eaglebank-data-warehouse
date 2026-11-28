# Bỏ vai trò User ở raw → staging: việc cần làm tiếp

Ngày thực hiện: 27/11/2026. `etl/load_staging.py` đã sửa, đã chạy trực tiếp và đã ghi lên Neon.
Số liệu "mới" dưới đây lấy từ truy vấn Neon sau khi nạp. Số liệu "cũ" lấy từ Neon ngay trước khi nạp.

## Tóm tắt thay đổi dữ liệu

| Bảng staging | Cũ | Mới | Đã bỏ |
|---|---:|---:|---:|
| stg_disposition | 5.369 | 4.500 | 869 |
| stg_client | 5.369 | 4.500 | 869 |
| stg_card | 892 | 892 | 0 |
| stg_crm_events | 23.419 | 19.603 | 3.816 |
| stg_call_center | 2.504 | 2.110 | 394 |

- `stg_disposition` không còn cột `type`. Còn 3 cột: `disp_id`, `client_id`, `account_id`.
- 6 bảng còn lại (district, account, loan, trans, order, luxury_loan) không đổi số dòng.
- Dữ liệu trên R2 giữ nguyên, chỉ lọc trong DuckDB.
- Bảng từ file `crm_call_center_logs.csv` có tên trên Neon là `stg_call_center`.

## 1. Airflow: task `verify_staging`

**DAG sẽ báo lỗi ở `verify_staging` cho tới khi cập nhật.** `load_staging` vẫn chạy và ghi Neon bình thường.
Đã chạy thử `python etl/verify_staging.py`: đúng 4 bảng dưới đây báo LỆCH, 7 bảng còn lại khớp.

Sửa `EXPECTED_ROWS` trong `etl/verify_staging.py`:

| Dòng | Khóa | Giá trị cũ → mới |
|---:|---|---|
| 15 | `stg_client` | 5369 → **4500** |
| 16 | `stg_disposition` | 5369 → **4500** |
| 20 | `stg_crm_events` | 23419 → **19603** |
| 22 | `stg_call_center` | 2504 → **2110** |

- [ ] Sửa 4 số trên
- [ ] Chạy `python etl/verify_staging.py`, rồi trigger lại DAG

## 2. ETL_raw_to_staging.docx

Đã đối chiếu với bản `Downloads\ETL_raw_to_staging.docx` (sửa lần cuối 25/11/2026). File này chưa bị sửa.

### Phần chung
- [ ] **1.2 Luồng xử lý** (và Hình 1 nếu cần): giai đoạn 1 tạo thêm bảng phụ `disposition_base`, `user_clients`, lọc bỏ vai trò User và in số dòng đã bỏ. Giai đoạn 2 kiểm tra thêm `type` gốc và số dòng giữa các bảng.
- [ ] **Bảng 1 (mục 1.3)**: cột "Số dòng" là số dòng raw theo EDA nên giữ nguyên. Nên chú thích staging còn: client 4.500, disposition 4.500, crm_events 19.603, call center 2.110.
- [ ] **Bảng 2, quy tắc 3** ("Unknown luôn được phép"): ghi ngoại lệ `disposition.type` chỉ nhận Owner hoặc User.

### 3.3 client
- [ ] Câu mở đầu: "5.369 khách hàng" → raw 5.369, staging **4.500** (bỏ 869 khách chỉ xuất hiện trong dòng User).
- [ ] Bổ sung phép kiểm tra: số dòng bằng `stg_disposition`; mọi `client_id` nằm trong `stg_disposition`.

### 3.4 disposition
- [ ] Câu mở đầu: "5.369 dòng... Cả 4 cột được giữ" → raw 5.369 dòng, staging **4.500** dòng (chỉ Owner), giữ 3 cột.
- [ ] Bảng ánh xạ cột: dòng `type` đổi thành **Bỏ** (dùng để lọc Owner rồi bỏ cột).
- [ ] Yêu cầu: bỏ ý "Áp dụng quy tắc chung cho cột type"; thêm "chỉ giữ dòng Owner, mỗi tài khoản còn đúng 1 khách hàng, không thêm cột cờ".
- [ ] Phép kiểm tra: "type thuộc {Owner, User, Unknown}" → "type gốc thuộc {Owner, User}, kiểm tra trước khi lọc"; thêm: số dòng bằng `stg_account`, mỗi `account_id` đúng 1 dòng, `client_id` không trùng.

### 3.5 card
- [ ] Số dòng không đổi (892). Ghi thêm: kiểm tra "disp_id phải có trong stg_disposition" cũng chặn thẻ gắn với dòng User (hiện có 0 thẻ như vậy).

### 3.8 crm_events
- [ ] Câu mở đầu: "23.419 khiếu nại" → raw 23.419, staging **19.603** (bỏ 3.816 dòng của khách User, 16,29%).
- [ ] Bổ sung cách xử lý: bỏ dòng có `client_id` thuộc tập khách hàng User, tính từ disposition gốc. Không lọc theo "có trong stg_client", để `client_id` sai thật vẫn bị kiểm tra khóa ngoại phát hiện.

### 3.11 call center
- [ ] Câu mở đầu: "còn 2.504 dòng" → raw 3.999, bỏ 1.495 dòng `rand_client` rỗng còn 2.504, bỏ tiếp 394 dòng của khách User (15,73%), còn **2.110**.
- [ ] Bổ sung cách xử lý lọc khách User như mục 3.8.

### 4. Kết quả đối chiếu
- [ ] **Hình 2** (số dòng từng bảng): vẽ lại với số mới ở 4 bảng. Câu chú thích về nguồn số liệu (EDA / truy vấn Neon) cũng nên sửa.
- [ ] **Bảng 3**, dòng zipcode: "5.369 / 5.369" → **4.500 / 4.500**.
- [ ] **4.3 và Hình 3** (dung lượng): đo ngày 27/11/2026: database 151,0 MB (docx ghi 142 MB); stg_trans 137,67 MB (docx ghi 129 MB); stg_crm_events 3,16; stg_order 0,70; stg_client 0,39; stg_account 0,34; stg_disposition 0,30; stg_call_center 0,23; stg_luxury_loan 0,23; stg_loan 0,08; stg_card 0,07; stg_district 0,02. Dữ liệu stg_trans không đổi trong lần sửa này, nên chênh lệch ở bảng đó không phải do bỏ User (chưa tìm nguyên nhân; có thể do cách đo khác).

## 3. Phần EDA: khách hàng dưới 18 tuổi trong stg_client

Tính theo ngày sinh `fulldate` tại 31/12/2018 (sinh sau 31/12/2000):

| | Cũ | Mới |
|---|---:|---:|
| Khách dưới 18 tuổi | 72 | **57** |
| Tổng khách | 5.369 | 4.500 |
| Tỷ lệ | 1,34% | 1,27% |
| Ngày sinh sớm nhất | 20/08/1931 | 07/01/1938 |
| Ngày sinh muộn nhất | 27/09/2007 | 11/12/2002 |

Lưu ý: nếu đếm theo cột `age < 18` thì ra số khác (cũ 39, mới 26), tức cột `age` không khớp với tuổi tính tại 31/12/2018.
Khi cập nhật EDA nên dùng số theo `fulldate` và ghi rõ cách tính.

- [ ] Cập nhật số khách dưới 18 tuổi
- [ ] Rà lại các biểu đồ, số liệu EDA khác dựa trên client (phân bố tuổi, giới tính, địa lý), vì tập khách đã đổi

## 4. Lưu ý cho dbt

- `stg_disposition` chỉ còn Owner: nối khách hàng ↔ tài khoản **không cần lọc `type`**. Cột `type` không còn, model nào tham chiếu nó sẽ lỗi.
- Quan hệ khách hàng ↔ tài khoản là 1–1 (4.500 / 4.500, mỗi `account_id` và `client_id` xuất hiện đúng 1 lần).
- **Không có cờ nào** cho biết tài khoản từng có User. Nếu sau này cần, phải sửa lại bước raw → staging.
- Thẻ nối qua `disp_id` vẫn đủ 892, không thẻ nào mất chủ.

## 5. Gửi Hoàng (DA): ảnh hưởng tới fact CRM

| Bảng | Trước | Đã mất | Tỷ lệ mất | Còn lại | Khách có dữ liệu (cũ → mới) |
|---|---:|---:|---:|---:|---|
| stg_crm_events | 23.419 | 3.816 | 16,29% | 19.603 | 5.284 → 4.432 |
| stg_call_center | 2.504 | 394 | 15,73% | 2.110 | 2.019 → 1.706 |

- Dữ liệu bị bỏ là toàn bộ khiếu nại và cuộc gọi của khách chỉ có vai trò User. Tổng số khiếu nại, số cuộc gọi và các chỉ số tính từ chúng sẽ thấp hơn bản cũ.
- Mọi cuộc gọi còn lại vẫn nối được với khiếu nại trong `stg_crm_events` (0 dòng mồ côi).
- [ ] Hoàng xác nhận mức ảnh hưởng trước khi dựng fact CRM

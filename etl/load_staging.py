import os
import sys
import time
import duckdb
from dotenv import load_dotenv

load_dotenv()

BUCKET = os.environ["R2_BUCKET"]
STAGING_SCHEMA = "staging"
CUTOFF_DATE = "2018-12-31"


# ============ PHẦN 1: KẾT NỐI ============
def connect():
    con = duckdb.connect()
    con.execute("INSTALL httpfs; LOAD httpfs;")
    con.execute(f"""
        CREATE OR REPLACE SECRET r2_secret (
            TYPE r2,
            KEY_ID '{os.environ["R2_ACCESS_KEY_ID"]}',
            SECRET '{os.environ["R2_SECRET_ACCESS_KEY"]}',
            ACCOUNT_ID '{os.environ["R2_ACCOUNT_ID"]}'
        );
    """)
    con.execute("INSTALL postgres; LOAD postgres;")
    con.execute(
        f"ATTACH '{os.environ['NEON_CONNECTION_STRING']}' AS neon (TYPE postgres)"
    )
    return con


# ============ PHẦN 2: HÀM HỖ TRỢ ============
# --- Hàm sinh đoạn SQL biến đổi ---
def src(file):
    """Đọc file CSV từ R2, mọi cột là chữ (ta tự ép kiểu)."""
    return f"read_csv('r2://{BUCKET}/{file}', header=true, all_varchar=true)"


def unk(col):
    """Cắt khoảng trắng; rỗng hoặc null thì thành 'Unknown'."""
    return f"COALESCE(NULLIF(TRIM({col}), ''), 'Unknown')"


def to_client_id(col):
    """Số nguyên 1 -> 'C00000001' (C + 8 chữ số)."""
    return f"'C' || LPAD(NULLIF(TRIM({col}), ''), 8, '0')"


# --- Hàm sinh điều kiện CHỌN RA DÒNG SAI ---
def bad_id(col, prefix):
    """Khóa null hoặc sai mẫu <prefix> + 8 chữ số."""
    return f"{col} IS NULL OR NOT regexp_matches({col}, '^{prefix}[0-9]{{8}}$')"


def dup(table, col):
    """Giá trị bị trùng."""
    return f"{col} IN (SELECT {col} FROM {table} GROUP BY {col} HAVING count(*) > 1)"


def not_in_ref(col, ref_table, ref_col):
    """Null hoặc không tồn tại ở bảng cha."""
    return f"{col} IS NULL OR {col} NOT IN (SELECT {ref_col} FROM {ref_table})"


def not_in_set(col, values):
    """Giá trị ngoài danh sách hợp lệ ('Unknown' luôn được phép)."""
    items = ", ".join(f"'{v}'" for v in values + ["Unknown"])
    return f"{col} NOT IN ({items})"


def bad_date(col):
    """Ngày null hoặc sau ngày mốc."""
    return f"{col} IS NULL OR {col} > DATE '{CUTOFF_DATE}'"


# ============ PHẦN 3: KHAI BÁO TỪNG BẢNG ============
# --- Mã ngân hàng nhận trong completedorder.csv -> tên ngân hàng ---
BANK_CODES = {
    "AB": "JPMorgan Chase",
    "CD": "Bank of America",
    "EF": "Citigroup",
    "GH": "Wells Fargo & Co.",
    "IJ": "Goldman Sachs",
    "KL": "Morgan Stanley",
    "MN": "U.S. Bancorp",
    "OP": "PNC Financial Services",
    "QR": "TD Bank",
    "ST": "Capital One",
    "UV": "Bank of New York Mellon Corp.",
    "WX": "Charles Schwab Corp.",
    "YZ": "State Street Corp.",
}
BANK_NAMES = list(BANK_CODES.values())   # 13 tên, dùng lại ở phép kiểm tra
BANK_NAMES_SQL = ", ".join(f"'{name}'" for name in BANK_NAMES)
BANK_CASE_SQL = "\n".join(
    f"WHEN '{code}' THEN '{name}'" for code, name in BANK_CODES.items()
)

# --- Bảng phụ order_base: lệnh chuyển tiền đã làm sạch, bỏ 'Leasing Payment' ---
# Dùng để nối vào stg_trans (lấy order_id) và để dựng stg_order.
# Không nằm trong TABLES: không kiểm tra, không ghi lên Neon.
# IS DISTINCT FROM (không dùng "<>") để GIỮ các dòng k_symbol null.
ORDER_BASE_SQL = f"""
    SELECT
        CAST(order_id AS INTEGER)          AS order_id,
        TRIM(account_id)                   AS account_id,
        CASE TRIM(bank_to)
            {BANK_CASE_SQL}
            ELSE 'Unknown'
        END                                AS bank_to,
        LPAD(TRIM(account_to), 8, '0')     AS account_to,
        CAST(amount AS DECIMAL(12,2))      AS amount,
        CASE WHEN TRIM(k_symbol) = 'Household Payment'
             THEN 'Household'
             ELSE {unk('k_symbol')}
        END                                AS k_symbol
    FROM {src('completedorder.csv')}
    WHERE TRIM(k_symbol) IS DISTINCT FROM 'Leasing Payment'
"""

# --- Bảng phụ disposition_base: disposition gốc (đủ cả Owner và User), đã chuẩn hóa ---
# Dùng để kiểm tra type trước khi lọc, dựng stg_disposition và lọc stg_client.
# Không nằm trong TABLES: không ghi lên Neon.
DISPOSITION_BASE_SQL = f"""
    SELECT
        TRIM(disp_id)                AS disp_id,
        {to_client_id('client_id')}  AS client_id,
        TRIM(account_id)             AS account_id,
        TRIM(type)                   AS type
    FROM {src('completeddisposition.csv')}
"""

# --- Bảng phụ user_clients: khách hàng chỉ có vai trò User (không là Owner) ---
# Dùng để bỏ dữ liệu CRM của đúng nhóm khách này.
USER_CLIENTS_SQL = """
    SELECT client_id FROM memory.main.disposition_base
    WHERE type = 'User' AND client_id IS NOT NULL
    EXCEPT
    SELECT client_id FROM memory.main.disposition_base WHERE type = 'Owner'
"""

# Điều kiện CHỌN DÒNG CẦN BỎ ở 2 bảng CRM. Chỉ bỏ client_id thuộc user_clients;
# client_id null hoặc sai vẫn được giữ lại để phần kiểm tra phát hiện.
REMOVE_USER_CRM = "client_id IN (SELECT client_id FROM memory.main.user_clients)"

# Kiểm tra trên bảng phụ (cùng dạng với "checks" trong TABLES)
BASE_CHECKS = {
    "disposition_base": [
        # không dùng not_in_set vì hàm đó cho phép 'Unknown'
        ("type null hoặc ngoài {Owner, User}",
         "type IS NULL OR type NOT IN ('Owner', 'User')"),
    ],
}

# Các cặp bảng bắt buộc bằng số dòng nhau sau khi lọc
SAME_ROW_COUNT = [
    ("stg_disposition", "stg_account"),
    ("stg_client", "stg_disposition"),
]

# Các bảng cần in báo cáo "số dòng đã bỏ"
REMOVED_REPORT = ["stg_disposition", "stg_client", "stg_card",
                  "stg_crm_events", "stg_call_center"]

# "sql": dựng bảng; "remove" (nếu có): điều kiện xóa bớt dòng sau khi dựng
# "neon_types" (nếu có): cột cần đặt lại kiểu trên Neon
TABLES = {
    # ---------- district: không xử lý gì ----------
    "stg_district": {
        "sql": f"""
            SELECT *
            FROM read_csv('r2://{BUCKET}/completeddistrict.csv', header=true)
        """,
        "checks": [],
    },

    # ---------- account ----------
    "stg_account": {
        "sql": f"""
            SELECT
                TRIM(account_id)             AS account_id,
                CAST(district_id AS INTEGER) AS district_id,
                {unk('frequency')}           AS frequency,
                CAST(parseddate AS DATE)     AS created_date
            FROM {src('completedacct.csv')}
        """,
        "checks": [
            ("account_id null hoặc sai mẫu A + 8 số", bad_id("account_id", "A")),
            ("account_id bị trùng", dup("stg_account", "account_id")),
            # mỗi tài khoản phải còn dòng Owner trong stg_disposition
            ("account_id không có dòng nào trong stg_disposition",
             not_in_ref("account_id", "stg_disposition", "account_id")),
            ("district_id không có trong stg_district",
             not_in_ref("district_id", "stg_district", "district_id")),
            ("frequency ngoài danh sách hợp lệ",
             not_in_set("frequency", ["Monthly Issuance", "Weekly Issuance",
                                      "Issuance After Transaction"])),
            ("created_date null hoặc sau 31/12/2018", bad_date("created_date")),
        ],
    },

    # ---------- client ----------
    "stg_client": {
        "sql": f"""
            SELECT
                TRIM(client_id)              AS client_id,
                {unk('sex')}                 AS sex,
                CAST(fulldate AS DATE)       AS fulldate,
                CAST(age AS INTEGER)         AS age,
                {unk('city')}                AS city,
                {unk('state')}               AS state,
                COALESCE(LPAD(NULLIF(TRIM(zipcode), ''), 5, '0'), 'Unknown') AS zipcode,
                CAST(district_id AS INTEGER) AS district_id
            FROM {src('completedclient.csv')}
        """,
        # chỉ giữ khách hàng xuất hiện trong dòng Owner
        "remove": "client_id NOT IN (SELECT client_id "
                  "FROM memory.main.disposition_base WHERE type = 'Owner')",
        "checks": [
            ("client_id null hoặc sai mẫu C + 8 số", bad_id("client_id", "C")),
            ("client_id bị trùng", dup("stg_client", "client_id")),
            ("client_id không có trong stg_disposition",
             not_in_ref("client_id", "stg_disposition", "client_id")),
            ("sex ngoài danh sách hợp lệ", not_in_set("sex", ["Male", "Female"])),
            ("fulldate (ngày sinh) null hoặc ngoài 1900 – 31/12/2018",
             f"fulldate IS NULL OR fulldate < DATE '1900-01-01' "
             f"OR fulldate > DATE '{CUTOFF_DATE}'"),
            ("age ngoài khoảng 0 – 120", "age < 0 OR age > 120"),
            ("state không có trong stg_district",
             "state <> 'Unknown' AND state NOT IN (SELECT state_abbrev FROM stg_district)"),
            ("zipcode không đủ 5 chữ số",
             "zipcode <> 'Unknown' AND NOT regexp_matches(zipcode, '^[0-9]{5}$')"),
            ("district_id không có trong stg_district",
             not_in_ref("district_id", "stg_district", "district_id")),
        ],
    },

    # ---------- disposition: chỉ giữ Owner, bỏ cột type ----------
    "stg_disposition": {
        "sql": """
            SELECT disp_id, client_id, account_id
            FROM memory.main.disposition_base
            WHERE type = 'Owner'
        """,
        "checks": [
            ("disp_id null hoặc sai mẫu D + 8 số", bad_id("disp_id", "D")),
            ("disp_id bị trùng", dup("stg_disposition", "disp_id")),
            ("client_id không có trong stg_client",
             not_in_ref("client_id", "stg_client", "client_id")),
            ("account_id không có trong stg_account",
             not_in_ref("account_id", "stg_account", "account_id")),
            ("account_id bị trùng (mỗi tài khoản đúng 1 Owner)",
             dup("stg_disposition", "account_id")),
            ("client_id bị trùng", dup("stg_disposition", "client_id")),
        ],
    },

    # ---------- card ----------
    "stg_card": {
        "sql": f"""
            SELECT
                TRIM(card_id)           AS card_id,
                TRIM(disp_id)           AS disp_id,
                {unk('type')}           AS type,
                CAST("date" AS DATE)    AS "date"
            FROM {src('completedcard.csv')}
        """,
        "checks": [
            ("card_id null hoặc sai mẫu V + 8 số", bad_id("card_id", "V")),
            ("card_id bị trùng", dup("stg_card", "card_id")),
            # stg_disposition chỉ còn Owner: thẻ gắn với dòng User sẽ bị bắt ở đây
            ("disp_id không có trong stg_disposition (gồm thẻ gắn với dòng User)",
             not_in_ref("disp_id", "stg_disposition", "disp_id")),
            ("type ngoài danh sách hợp lệ",
             not_in_set("type", ["VISA Standard", "VISA Signature", "VISA Infinite"])),
            ("date null hoặc sau 31/12/2018", bad_date('"date"')),
        ],
    },

    # ---------- loan ----------
    "stg_loan": {
        "sql": f"""
            SELECT
                NULLIF(TRIM(loan_id), '')    AS loan_id,
                TRIM(account_id)             AS account_id,
                CAST(amount AS INTEGER)      AS amount,
                CAST(duration AS INTEGER)    AS duration,
                CAST(payments AS INTEGER)    AS payments,
                {unk('status')}              AS status,
                CASE TRIM(status)
                    WHEN 'A' THEN 'Completed - Paid'
                    WHEN 'B' THEN 'Completed - Defaulted'
                    WHEN 'C' THEN 'Active - Current'
                    WHEN 'D' THEN 'Active - Delinquent'
                    ELSE 'Unknown'
                END                          AS status_desc,
                CAST(location AS INTEGER)    AS district_id,
                {unk('purpose')}             AS purpose,
                CAST("date" AS DATE)         AS "date"
            FROM {src('completedloan.csv')}
        """,
        # DuckDB không giữ độ dài VARCHAR nên đặt kiểu trên Neon sau khi tạo bảng
        "neon_types": {"loan_id": "varchar(20)"},
        "checks": [
            ("loan_id null", "loan_id IS NULL"),
            ("loan_id dài quá 20 ký tự", "length(loan_id) > 20"),
            ("loan_id bị trùng", dup("stg_loan", "loan_id")),
            ("account_id null hoặc sai mẫu A + 8 số", bad_id("account_id", "A")),
            ("account_id không có trong stg_account",
             not_in_ref("account_id", "stg_account", "account_id")),
            ("account_id bị trùng (mỗi tài khoản tối đa 1 khoản vay)",
             dup("stg_loan", "account_id")),
            ("amount null hoặc <= 0", "amount IS NULL OR amount <= 0"),
            ("duration ngoài {12, 24, 36, 48, 60}",
             "duration IS NULL OR duration NOT IN (12, 24, 36, 48, 60)"),
            ("payments null hoặc <= 0", "payments IS NULL OR payments <= 0"),
            ("status ngoài danh sách hợp lệ",
             not_in_set("status", ["A", "B", "C", "D"])),
            ("district_id không có trong stg_district",
             not_in_ref("district_id", "stg_district", "district_id")),
            ("purpose ngoài danh sách hợp lệ",
             not_in_set("purpose", ["home", "home_improvement", "car",
                                    "debt_consolidation"])),
            ("date null hoặc sau 31/12/2018", bad_date('"date"')),
        ],
    },

    # ---------- trans (1,06 triệu dòng) ----------
    "stg_trans": {
        "sql": f"""
            WITH base AS (
                SELECT *,
                       -- đổi 'HH:MM:SS' thành tổng số giây, kể cả khi phút hoặc giây = 60
                       CAST(split_part(fulltime, ':', 1) AS INTEGER) * 3600
                     + CAST(split_part(fulltime, ':', 2) AS INTEGER) * 60
                     + CAST(split_part(fulltime, ':', 3) AS INTEGER) AS total_sec
                FROM {src('completedtrans.csv')}
            ),
            -- gắn order_id cho giao dịch chuyển tiền khớp một lệnh trong order_base
            -- (điều kiện operation nằm trong ON để không mất dòng nào)
            joined AS (
                SELECT base.*, o.order_id
                FROM base
                LEFT JOIN memory.main.order_base o
                  ON TRIM(base.operation) = 'Remittance to Another Bank'
                 AND TRIM(base.account_id) = o.account_id
                 AND CAST(base.amount AS DECIMAL(12,2)) = o.amount
                 AND TRIM(base.bank) = o.bank_to
            )
            SELECT
                TRIM(trans_id)               AS trans_id,
                TRIM(account_id)             AS account_id,
                {unk('type')}                AS type,
                CASE WHEN TRIM(k_symbol) = 'Interest Credited'
                     THEN 'Interest Credited'
                     ELSE {unk('operation')}
                END                          AS operation,
                CAST(amount AS DECIMAL(12,2))  AS amount,
                CAST(balance AS DECIMAL(12,2)) AS balance,
                {unk('k_symbol')}            AS k_symbol,
                {unk('bank')}                AS bank,
                CAST("date" AS DATE)         AS "date",
                -- đổi tổng số giây ngược lại thành giờ:phút:giây hợp lệ
                make_time(total_sec // 3600,
                          (total_sec % 3600) // 60,
                          CAST(total_sec % 60 AS DOUBLE)) AS fulltime,
                CAST(order_id AS INTEGER)    AS order_id
            FROM joined
        """,
        "checks": [
            ("trans_id null hoặc sai mẫu T + 8 số", bad_id("trans_id", "T")),
            ("trans_id bị trùng", dup("stg_trans", "trans_id")),
            ("account_id không có trong stg_account",
             not_in_ref("account_id", "stg_account", "account_id")),
            ("type ngoài danh sách hợp lệ", not_in_set("type", ["Credit", "Debit"])),
            ("operation ngoài danh sách hợp lệ",
             not_in_set("operation", ["Credit in Cash", "Collection from Another Bank",
                                      "Cash Withdrawal", "Remittance to Another Bank",
                                      "Credit Card Withdrawal", "Interest Credited"])),
            ("k_symbol ngoài danh sách hợp lệ",
             not_in_set("k_symbol", ["Household", "Insurance Payment", "Loan Payment",
                                     "Payment on Statement", "Interest Credited",
                                     "Sanction Interest", "Old Age Pension"])),
            ("amount null hoặc < 0", "amount IS NULL OR amount < 0"),
            ("balance null", "balance IS NULL"),
            ("date null hoặc sau 31/12/2018", bad_date('"date"')),
            ("fulltime null", "fulltime IS NULL"),
            # Nếu phép nối order_base làm nhân dòng, check "trans_id bị trùng" ở trên sẽ bắt.
            ("order_id không có trong stg_order",
             "order_id IS NOT NULL AND order_id NOT IN (SELECT order_id FROM stg_order)"),
        ],
    },

    # ---------- crm_events ----------
    "stg_crm_events": {
        "sql": f"""
            SELECT
                TRIM(complaint_id)                    AS complaint_id,
                {to_client_id('client_id')}           AS client_id,
                CAST(date_received AS DATE)           AS date_received,
                CAST(date_sent_to_company AS DATE)    AS date_sent_to_company,
                {unk('product')}                      AS product,
                {unk('sub_product')}                  AS sub_product,
                {unk('issue')}                        AS issue,
                {unk('submitted_via')}                AS submitted_via,
                {unk('company_response_to_consumer')} AS company_response_to_consumer,
                {unk('timely_response')}              AS timely_response,
                {unk('consumer_disputed')}            AS consumer_disputed
            FROM {src('crm_events.csv')}
        """,
        "remove": REMOVE_USER_CRM,
        "checks": [
            ("complaint_id null", "complaint_id IS NULL"),
            ("complaint_id bị trùng", dup("stg_crm_events", "complaint_id")),
            ("client_id null hoặc sai mẫu C + 8 số", bad_id("client_id", "C")),
            ("client_id không có trong stg_client",
             not_in_ref("client_id", "stg_client", "client_id")),
            ("product ngoài danh sách hợp lệ",
             not_in_set("product", ["Bank account or service", "Credit card"])),
            ("submitted_via ngoài danh sách hợp lệ",
             not_in_set("submitted_via", ["Web", "Referral", "Phone",
                                          "Postal mail", "Fax", "Email"])),
            ("timely_response ngoài {Yes, No}",
             not_in_set("timely_response", ["Yes", "No"])),
            ("consumer_disputed ngoài {Yes, No}",
             not_in_set("consumer_disputed", ["Yes", "No"])),
            ("date_received null hoặc sau 31/12/2018", bad_date("date_received")),
            ("date_sent_to_company null hoặc sau 31/12/2018",
             bad_date("date_sent_to_company")),
        ],
    },

    # ---------- order: lệnh chuyển tiền + thống kê lần thực hiện từ stg_trans ----------
    "stg_order": {
        "sql": """
            SELECT
                o.order_id, o.account_id, o.bank_to, o.account_to, o.amount, o.k_symbol,
                MIN(t."date")          AS first_exec_date,
                MAX(t."date")          AS last_exec_date,
                COUNT(t.trans_id)      AS n_exec,
                COALESCE(MAX(t."date") >= DATE '2018-12-01', false) AS is_active
            FROM memory.main.order_base o
            LEFT JOIN memory.main.stg_trans t ON t.order_id = o.order_id
            GROUP BY o.order_id, o.account_id, o.bank_to, o.account_to, o.amount, o.k_symbol
        """,
        "checks": [
            ("order_id null", "order_id IS NULL"),
            ("order_id bị trùng", dup("stg_order", "order_id")),
            ("account_id không có trong stg_account",
             not_in_ref("account_id", "stg_account", "account_id")),
            # không dùng not_in_set vì hàm đó cho phép 'Unknown'
            ("bank_to ngoài 13 ngân hàng (kể cả Unknown)",
             f"bank_to NOT IN ({BANK_NAMES_SQL})"),
            ("account_to null hoặc không đủ 8 chữ số",
             "account_to IS NULL OR NOT regexp_matches(account_to, '^[0-9]{8}$')"),
            ("amount null hoặc <= 0", "amount IS NULL OR amount <= 0"),
            ("k_symbol ngoài danh sách hợp lệ",
             not_in_set("k_symbol", ["Household", "Loan Payment", "Insurance Payment"])),
            ("n_exec < 0", "n_exec < 0"),
            ("is_active = true nhưng last_exec_date null hoặc trước 01/12/2018",
             "is_active AND (last_exec_date IS NULL OR last_exec_date < DATE '2018-12-01')"),
        ],
    },

    # ---------- luxury_loan ----------
    "stg_luxury_loan": {
        "sql": f"""
            WITH base AS (
                SELECT *,
                       -- số kỳ đã trả, không vượt quá số tháng từ ngày giải ngân đến 12/2018
                       LEAST(CAST(total_past_payments AS INTEGER),
                             (2018 - year(CAST(funded_date AS DATE))) * 12
                           + (12 - month(CAST(funded_date AS DATE)))) AS p,
                       CAST(interest_rate AS DOUBLE) / 12          AS r,   -- lãi suất tháng
                       CAST(duration_years AS INTEGER) * 12        AS n    -- tổng số kỳ
                FROM {src('luxuryloanportfolio.csv')}
                WHERE CAST(funded_date AS DATE) <= DATE '{CUTOFF_DATE}'
                  AND TRIM(loan_id) <> 'LL0000608'
            )
            SELECT
                TRIM(loan_id)                          AS loan_id,
                'LC' || SUBSTR(TRIM(loan_id), 3)       AS luxury_customer_id,
                CAST(funded_amount AS DECIMAL(14,2))   AS funded_amount,
                CAST(funded_date AS DATE)              AS funded_date,
                CAST(duration_years AS INTEGER)        AS duration_years,
                CAST(interest_rate AS DOUBLE)          AS interest_rate,
                CAST(payments AS DECIMAL(14,2))        AS payments,
                p                                      AS total_past_payments,
                -- dư nợ còn lại sau p kỳ (tính bằng DOUBLE rồi mới ép DECIMAL)
                CAST(ROUND(CAST(funded_amount AS DOUBLE)
                           * (pow(1 + r, n) - pow(1 + r, p))
                           / (pow(1 + r, n) - 1), 2) AS DECIMAL(14,2)) AS loan_balance,
                CAST(property_value AS DECIMAL(14,2))  AS property_value,
                {unk("REPLACE(purpose, 'commerical', 'commercial')")} AS purpose,
                CAST(employment_length AS INTEGER)     AS employment_length
            FROM base
        """,
        "checks": [
            ("loan_id null hoặc sai mẫu LL + 7 số",
             "loan_id IS NULL OR NOT regexp_matches(loan_id, '^LL[0-9]{7}$')"),
            ("loan_id bị trùng", dup("stg_luxury_loan", "loan_id")),
            ("luxury_customer_id bị trùng",
             dup("stg_luxury_loan", "luxury_customer_id")),
            ("funded_amount null hoặc <= 0", "funded_amount IS NULL OR funded_amount <= 0"),
            ("payments null hoặc <= 0", "payments IS NULL OR payments <= 0"),
            ("property_value null hoặc <= 0",
             "property_value IS NULL OR property_value <= 0"),
            ("duration_years ngoài {10, 15, 20, 30}",
             "duration_years IS NULL OR duration_years NOT IN (10, 15, 20, 30)"),
            ("interest_rate null hoặc ngoài (0, 1)",
             "interest_rate IS NULL OR interest_rate <= 0 OR interest_rate >= 1"),
            ("total_past_payments null hoặc ngoài 0 – duration_years*12",
             "total_past_payments IS NULL OR total_past_payments < 0 "
             "OR total_past_payments > duration_years * 12"),
            ("loan_balance null hoặc ngoài 0 – funded_amount",
             "loan_balance IS NULL OR loan_balance < 0 OR loan_balance > funded_amount"),
            ("purpose ngoài danh sách hợp lệ",
             not_in_set("purpose", ["home", "investment property",
                                    "commercial property", "boat", "plane"])),
            ("funded_date null hoặc sau 31/12/2018", bad_date("funded_date")),
        ],
    },

    # ---------- call_center (chỉ giữ cuộc gọi có rand_client) ----------
    "stg_call_center": {
        "sql": f"""
            SELECT
                CAST(date_received AS DATE)                AS date_received,
                TRIM(complaint_id)                         AS complaint_id,
                'C' || LPAD(CAST(CAST(CAST(rand_client AS DOUBLE) AS INTEGER)
                                 AS VARCHAR), 8, '0')      AS client_id,
                CAST(CAST(call_id AS DOUBLE) AS INTEGER)   AS call_id,
                CAST(CAST(priority AS DOUBLE) AS INTEGER)  AS priority,
                CASE WHEN TRIM(server) = 'NO_SERVER' THEN 'Unknown'
                     ELSE {unk('server')}
                END                                        AS server,
                CAST(ser_start AS TIME)                    AS ser_start,
                CAST(ser_exit AS TIME)                     AS ser_exit,
                CAST(ser_time AS TIME)                     AS ser_time
            FROM {src('crm_call_center_logs.csv')}
            WHERE NULLIF(TRIM(rand_client), '') IS NOT NULL
        """,
        "remove": REMOVE_USER_CRM,
        "checks": [
            ("call_id null", "call_id IS NULL"),
            ("call_id bị trùng", dup("stg_call_center", "call_id")),
            ("complaint_id bị trùng", dup("stg_call_center", "complaint_id")),
            ("complaint_id không có trong stg_crm_events",
             not_in_ref("complaint_id", "stg_crm_events", "complaint_id")),
            ("client_id null hoặc sai mẫu C + 8 số", bad_id("client_id", "C")),
            ("client_id không có trong stg_client",
             not_in_ref("client_id", "stg_client", "client_id")),
            ("priority ngoài {0, 1, 2}", "priority IS NULL OR priority NOT IN (0, 1, 2)"),
            ("date_received null hoặc sau 31/12/2018", bad_date("date_received")),
            ("ser_start null", "ser_start IS NULL"),
            ("ser_exit null", "ser_exit IS NULL"),
            ("ser_time null", "ser_time IS NULL"),
        ],
    },
}


# ============ PHẦN 4: KIỂM TRA ============
def count_rows(con, table):
    """Số dòng của một bảng tạm trong bộ nhớ."""
    return con.execute(f"SELECT count(*) FROM memory.main.{table}").fetchone()[0]


def run_checks(con):
    problems = 0
    # gộp kiểm tra của bảng phụ và của các bảng staging
    all_checks = dict(BASE_CHECKS)
    all_checks.update({table: cfg["checks"] for table, cfg in TABLES.items()})
    for table, checks in all_checks.items():
        for description, bad_row_condition in checks:
            n = con.execute(
                f"SELECT count(*) FROM memory.main.{table} WHERE {bad_row_condition}"
            ).fetchone()[0]
            if n > 0:
                problems += 1
                print(f"[LỖI] {table}: {description} -> {n} dòng. Ví dụ:")
                rows = con.execute(
                    f"SELECT * FROM memory.main.{table} "
                    f"WHERE {bad_row_condition} LIMIT 5"
                ).fetchall()
                for r in rows:
                    print("      ", r)

    # kiểm tra các cặp bảng bằng số dòng
    for table_a, table_b in SAME_ROW_COUNT:
        n_a = count_rows(con, table_a)
        n_b = count_rows(con, table_b)
        if n_a != n_b:
            problems += 1
            print(f"[LỖI] {table_a} có {n_a} dòng, khác {table_b} ({n_b} dòng)")
    return problems


# ============ PHẦN 5: CHẠY TỔNG ============
def main():
    con = connect()

    # Giai đoạn 1: đọc từ R2 + biến đổi, lưu tạm trong bộ nhớ
    # Bảng phụ order_base tạo trước, vì stg_trans và stg_order đều dùng nó
    t0 = time.time()
    con.execute(f"CREATE OR REPLACE TABLE memory.main.order_base AS {ORDER_BASE_SQL}")
    n = con.execute("SELECT count(*) FROM memory.main.order_base").fetchone()[0]
    print(f"[OK] đọc + biến đổi order_base: {n} dòng ({time.time() - t0:.1f}s)")

    # Bảng phụ cho việc bỏ vai trò User (tạo trước các bảng staging)
    t0 = time.time()
    con.execute(
        f"CREATE OR REPLACE TABLE memory.main.disposition_base AS {DISPOSITION_BASE_SQL}"
    )
    con.execute(f"CREATE OR REPLACE TABLE memory.main.user_clients AS {USER_CLIENTS_SQL}")
    n_disp = count_rows(con, "disposition_base")
    print(f"[OK] đọc + biến đổi disposition_base: {n_disp} dòng, "
          f"{count_rows(con, 'user_clients')} khách chỉ là User ({time.time() - t0:.1f}s)")

    # Số dòng trước khi lọc. stg_disposition lọc ngay trong SQL nên lấy từ bảng gốc.
    rows_before = {"stg_disposition": n_disp}

    for table, cfg in TABLES.items():
        t0 = time.time()
        con.execute(f"CREATE OR REPLACE TABLE memory.main.{table} AS {cfg['sql']}")
        rows_before.setdefault(table, count_rows(con, table))
        if "remove" in cfg:
            con.execute(f"DELETE FROM memory.main.{table} WHERE {cfg['remove']}")
        n = count_rows(con, table)
        print(f"[OK] đọc + biến đổi {table}: {n} dòng ({time.time() - t0:.1f}s)")

    # Báo cáo số dòng đã bỏ (trước - sau)
    for table in REMOVED_REPORT:
        before = rows_before[table]
        after = count_rows(con, table)
        print(f"[ĐÃ BỎ] {table}: trước {before}, sau {after}, đã bỏ {before - after}")

    # Giai đoạn 2: kiểm tra, có lỗi thì dừng
    if run_checks(con) > 0:
        print("\nDỪNG: có vi phạm, CHƯA ghi gì lên Neon.")
        sys.exit(1)
    print("[OK] không có vi phạm")

    # Giai đoạn 3: ghi lên Neon trong một giao dịch
    con.execute(f"CREATE SCHEMA IF NOT EXISTS neon.{STAGING_SCHEMA}")
    con.execute("BEGIN")
    try:
        for table, cfg in TABLES.items():
            t0 = time.time()
            con.execute(f"DROP TABLE IF EXISTS neon.{STAGING_SCHEMA}.{table}")
            con.execute(
                f"CREATE TABLE neon.{STAGING_SCHEMA}.{table} AS "
                f"SELECT * FROM memory.main.{table}"
            )
            # đặt lại kiểu cột bằng lệnh Postgres, vẫn nằm trong giao dịch này
            for col, col_type in cfg.get("neon_types", {}).items():
                con.execute(
                    f"CALL postgres_execute('neon', 'ALTER TABLE "
                    f"{STAGING_SCHEMA}.{table} ALTER COLUMN {col} TYPE {col_type}')"
                )
            print(f"[GHI] {STAGING_SCHEMA}.{table} ({time.time() - t0:.1f}s)")
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        print("LỖI khi ghi, đã hoàn tác, Neon giữ nguyên như cũ.")
        raise

    # Đối chiếu số dòng sau khi ghi
    for table in TABLES:
        n_local = con.execute(f"SELECT count(*) FROM memory.main.{table}").fetchone()[0]
        n_neon = con.execute(
            f"SELECT count(*) FROM neon.{STAGING_SCHEMA}.{table}"
        ).fetchone()[0]
        status = "khớp" if n_local == n_neon else "LỆCH"
        print(f"[ĐỐI CHIẾU] {STAGING_SCHEMA}.{table}: {n_neon} dòng ({status})")


if __name__ == "__main__":
    main()
"""Đối chiếu số dòng 11 bảng staging.stg_* trên Neon với số kỳ vọng (chỉ đọc)."""
import os
import sys
import duckdb
from dotenv import load_dotenv

load_dotenv()

STAGING_SCHEMA = "staging"

# Số dòng kỳ vọng của từng bảng sau khi load_staging.py chạy đúng
EXPECTED_ROWS = {
    "stg_district": 77,
    "stg_account": 4500,
    "stg_client": 4500,
    "stg_disposition": 4500,
    "stg_card": 892,
    "stg_loan": 682,
    "stg_trans": 1056320,
    "stg_crm_events": 19603,
    "stg_order": 6130,
    "stg_call_center": 2110,
    "stg_luxury_loan": 1456,
}


def main():
    # --- Kết nối Neon ở chế độ CHỈ ĐỌC ---
    con = duckdb.connect()
    con.execute("INSTALL postgres; LOAD postgres;")
    con.execute(
        f"ATTACH '{os.environ['NEON_CONNECTION_STRING']}' AS neon "
        f"(TYPE postgres, READ_ONLY)"
    )

    # --- Đếm dòng từng bảng và so với kỳ vọng ---
    print(f"{'bảng':<18}| {'kỳ vọng':>9} | {'thực tế':>9} | kết quả")
    print("-" * 52)
    failed = []
    for table, expected in EXPECTED_ROWS.items():
        try:
            actual = con.execute(
                f"SELECT count(*) FROM neon.{STAGING_SCHEMA}.{table}"
            ).fetchone()[0]
        except Exception:
            actual = None   # bảng không tồn tại hoặc không đọc được
        if actual == expected:
            status = "khớp"
        else:
            status = "LỆCH" if actual is not None else "KHÔNG CÓ BẢNG"
            failed.append(table)
        shown = actual if actual is not None else "-"
        print(f"{table:<18}| {expected:>9} | {shown:>9} | {status}")

    # --- Kết luận ---
    if failed:
        print(f"\nLỖI: {len(failed)} bảng không đạt: {', '.join(failed)}")
        sys.exit(1)
    print(f"\nOK: cả {len(EXPECTED_ROWS)} bảng staging khớp số dòng kỳ vọng.")


if __name__ == "__main__":
    main()

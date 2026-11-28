"""Kiểm tra 11 file CSV nguồn có mặt và đọc được trên R2 (chỉ đọc, không ghi gì)."""
import os
import sys
import duckdb
from dotenv import load_dotenv

load_dotenv()

# 11 file mà load_staging.py cần, nằm thẳng trong bucket
SOURCE_FILES = [
    "completeddistrict.csv",
    "completedacct.csv",
    "completedclient.csv",
    "completeddisposition.csv",
    "completedcard.csv",
    "completedloan.csv",
    "completedtrans.csv",
    "crm_events.csv",
    "completedorder.csv",
    "luxuryloanportfolio.csv",
    "crm_call_center_logs.csv",
]


def main():
    # --- Kết nối R2 (giống connect() trong load_staging.py) ---
    bucket = os.environ["R2_BUCKET"]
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

    # --- Thử đọc 1 dòng đầu của từng file ---
    missing = []
    for file in SOURCE_FILES:
        try:
            con.execute(
                f"SELECT 1 FROM read_csv('r2://{bucket}/{file}', "
                f"header=true, all_varchar=true) LIMIT 1"
            ).fetchall()
            print(f"[OK]   {file}")
        except Exception as e:
            # chỉ in loại lỗi + dòng đầu thông báo, không in cấu hình kết nối
            reason = str(e).splitlines()[0][:150]
            print(f"[THIẾU] {file}: {type(e).__name__} - {reason}")
            missing.append(file)

    # --- Kết luận ---
    if missing:
        print(f"\nLỖI: {len(missing)}/{len(SOURCE_FILES)} file thiếu hoặc không đọc được:")
        for file in missing:
            print("   -", file)
        sys.exit(1)
    print(f"\nOK: đủ {len(SOURCE_FILES)} file nguồn trên R2.")


if __name__ == "__main__":
    main()

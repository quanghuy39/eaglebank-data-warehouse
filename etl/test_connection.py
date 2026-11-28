import os
import duckdb
from dotenv import load_dotenv

# 1. Đọc file .env vào biến môi trường
load_dotenv()

# 2. Tạo kết nối DuckDB (chạy trong bộ nhớ, không tạo file)
con = duckdb.connect()

# 3. Cấu hình để DuckDB đọc được R2
con.execute("INSTALL httpfs; LOAD httpfs;")
con.execute(f"""
    CREATE OR REPLACE SECRET r2_secret (
        TYPE r2,
        KEY_ID '{os.environ["R2_ACCESS_KEY_ID"]}',
        SECRET '{os.environ["R2_SECRET_ACCESS_KEY"]}',
        ACCOUNT_ID '{os.environ["R2_ACCOUNT_ID"]}'
    );
""")

# 4. Thử đọc 1 file từ R2
bucket = os.environ["R2_BUCKET"]
n = con.execute(
    f"SELECT count(*) FROM read_csv('r2://{bucket}/completeddistrict.csv')"
).fetchone()[0]
print(f"[R2] completeddistrict.csv có {n} dòng (kỳ vọng: 77)")

# 5. Thử nối vào Neon
con.execute("INSTALL postgres; LOAD postgres;")
con.execute(
    f"ATTACH '{os.environ['NEON_CONNECTION_STRING']}' AS neon (TYPE postgres)"
)
row = con.execute(
    "SELECT * FROM postgres_query('neon', 'SELECT current_database(), current_user')"
).fetchone()
print(f"[Neon] database = {row[0]}, user = {row[1]}")
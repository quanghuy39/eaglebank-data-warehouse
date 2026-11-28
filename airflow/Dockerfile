# Lấy image Airflow chính thức, cố định phiên bản 3.4.0
FROM apache/airflow:3.4.0

# Cài thêm thư viện cho các script ETL, đúng phiên bản đang chạy ổn trên máy
# Ghi kèm apache-airflow==3.4.0 để pip không tự nâng/hạ Airflow khi cài duckdb
RUN pip install --no-cache-dir \
    "apache-airflow==3.4.0" \
    "duckdb==2.0.0" \
    "python-dotenv==1.2.4"

# Cài sẵn 2 extension DuckDB mà load_staging.py dùng:
#   httpfs   -> đọc file từ R2
#   postgres -> ghi lên Neon
# Cài lúc build để mỗi lần chạy task không phải tải lại
RUN python -c "import duckdb; con = duckdb.connect(); con.install_extension('httpfs'); con.install_extension('postgres')"
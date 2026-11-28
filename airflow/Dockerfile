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

# Cài dbt vào môi trường ảo (venv) riêng /opt/dbt-venv, KHÔNG cài chung với Airflow:
# dbt-core cần pathspec < 0.13, còn Airflow đang dùng pathspec 1.1.1.
# Cài chung thì pip sẽ hạ pathspec xuống và có thể làm hỏng Airflow.
# Tạo venv từ Python gốc /usr/python (không phải từ venv của Airflow).
# Phiên bản dbt phải khớp dbt_eaglebank/requirements-dbt.txt
USER root
RUN /usr/python/bin/python3 -m venv /opt/dbt-venv \
 && /opt/dbt-venv/bin/pip install --no-cache-dir \
        "dbt-core==1.11.17" \
        "dbt-postgres==1.11.0"
# Trở lại user airflow như image gốc
USER airflow
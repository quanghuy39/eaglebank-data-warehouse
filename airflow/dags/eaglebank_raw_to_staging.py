"""Eagle National Bank: R2 (CSV thô) -> Neon schema staging.

Chạy tay (schedule=None). Mỗi lần chạy nạp lại toàn bộ, không incremental.
Các script ETL nằm ở thư mục kho, được gắn vào container tại /opt/kho.
"""
from datetime import datetime, timedelta

from airflow.sdk import DAG
from airflow.providers.standard.operators.bash import BashOperator

ETL_DIR = "/opt/kho/etl"

with DAG(
    dag_id="eaglebank_raw_to_staging",
    schedule=None,                     # chỉ chạy khi bấm Trigger
    start_date=datetime(2026, 1, 1),
    catchup=False,
    max_active_runs=1,                 # không cho 2 lần nạp chồng nhau
    tags=["staging"],
) as dag:

    # 1. Kiểm tra đủ 11 file CSV trên R2 (chỉ đọc).
    #    Lỗi mạng thường tự hết nên thử lại 2 lần.
    check_r2_sources = BashOperator(
        task_id="check_r2_sources",
        bash_command=f"python {ETL_DIR}/check_r2_sources.py",
        retries=2,
        retry_delay=timedelta(minutes=1),
    )

    # 2. Nạp 11 bảng staging (DROP + CREATE trong một giao dịch).
    #    Để nguyên một task: bảng tạm DuckDB nằm trong bộ nhớ của tiến trình này,
    #    và phải ghi đủ 11 bảng hoặc không ghi bảng nào.
    #    Không thử lại: dữ liệu sai thì chạy lại vẫn sai.
    load_staging = BashOperator(
        task_id="load_staging",
        bash_command=f"python {ETL_DIR}/load_staging.py",
        retries=0,
    )

    # 3. Đối chiếu số dòng trên Neon (chỉ đọc).
    #    Thử lại 1 lần vì Neon có thể đang ngủ, khởi động chậm.
    verify_staging = BashOperator(
        task_id="verify_staging",
        bash_command=f"python {ETL_DIR}/verify_staging.py",
        retries=1,
        retry_delay=timedelta(minutes=1),
    )

    check_r2_sources >> load_staging >> verify_staging

    # Sau này: thêm task dbt_build (ví dụ BashOperator chạy "dbt build")
    # rồi nối vào cuối:  verify_staging >> dbt_build

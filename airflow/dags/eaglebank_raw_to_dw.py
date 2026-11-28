"""Eagle National Bank: R2 (CSV thô) -> Neon schema staging -> schema data_warehouse.

Chạy tay (schedule=None). Mỗi lần chạy nạp lại toàn bộ, không incremental.
Các script ETL và project dbt nằm ở thư mục kho, được gắn vào container tại /opt/kho.
"""
from datetime import datetime, timedelta

from airflow.sdk import DAG
from airflow.providers.standard.operators.bash import BashOperator

ETL_DIR = "/opt/kho/etl"
DBT_DIR = "/opt/kho/dbt_eaglebank"

with DAG(
    dag_id="eaglebank_raw_to_dw",
    schedule=None,                     # chỉ chạy khi bấm Trigger
    start_date=datetime(2026, 1, 1),
    catchup=False,
    max_active_runs=1,                 # không cho 2 lần nạp chồng nhau
    tags=["staging", "dbt"],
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

    # 4. Dựng kho data_warehouse: seed + model + test (dbt build).
    #    Có model hoặc test lỗi thì dbt trả mã lỗi khác 0 -> task FAILED -> DAG báo lỗi.
    #    Không thử lại: test sai thì chạy lại vẫn sai.
    #    Lệnh kết thúc bằng "build", không kết thúc bằng ".sh"
    #    (nếu kết thúc bằng ".sh", Airflow sẽ coi đó là tên file template và báo lỗi).
    dbt_build = BashOperator(
        task_id="dbt_build",
        bash_command=f"bash {DBT_DIR}/run_dbt.sh build",
        retries=0,
        execution_timeout=timedelta(minutes=20),   # quá 20 phút thì dừng và báo lỗi
    )

    check_r2_sources >> load_staging >> verify_staging >> dbt_build

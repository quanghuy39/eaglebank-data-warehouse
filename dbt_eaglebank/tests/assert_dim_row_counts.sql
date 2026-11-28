-- Kiểm tra số dòng của 11 bảng dim.
-- Test đạt khi truy vấn không trả về dòng nào; mỗi dòng trả về là 1 bảng bị lệch.

with row_counts as (
    select 'dim_date' as table_name, 2922 as expected_rows, count(*) as actual_rows from {{ ref('dim_date') }}
    union all
    select 'dim_district', 77, count(*) from {{ ref('dim_district') }}
    union all
    select 'dim_retail_customer', 4500, count(*) from {{ ref('dim_retail_customer') }}
    union all
    select 'dim_luxury_customer', 1456, count(*) from {{ ref('dim_luxury_customer') }}
    union all
    select 'dim_account', 4500, count(*) from {{ ref('dim_account') }}
    union all
    select 'dim_trans_type', 14, count(*) from {{ ref('dim_trans_type') }}
    union all
    select 'dim_loan', 682, count(*) from {{ ref('dim_loan') }}
    union all
    select 'dim_crm_issue', 57, count(*) from {{ ref('dim_crm_issue') }}
    union all
    select 'dim_crm_channel', 136, count(*) from {{ ref('dim_crm_channel') }}
    union all
    select 'dim_order', 6130, count(*) from {{ ref('dim_order') }}
    union all
    select 'dim_luxury_loan', 1456, count(*) from {{ ref('dim_luxury_loan') }}
)

select *
from row_counts
where actual_rows <> expected_rows

-- Kiểm tra số dòng của 4 bảng fact.
-- Test đạt khi truy vấn không trả về dòng nào; mỗi dòng trả về là 1 bảng bị lệch.

-- Số snapshot kỳ vọng, tính riêng từ stg_loan:
-- mỗi khoản vay = số tháng lịch từ tháng giải ngân tới 12/2018, cộng 1 (tính cả tháng đầu).
with expected_snapshot as (
    select sum(
        (2018 * 12 + 12)
        - (extract(year from date) * 12 + extract(month from date))
        + 1
    ) as expected_rows
    from {{ source('staging', 'stg_loan') }}
),

row_counts as (
    select 'fct_transactions' as table_name, 1056320 as expected_rows, count(*) as actual_rows
    from {{ ref('fct_transactions') }}
    union all
    select 'fct_luxury_loans', 1456, count(*) from {{ ref('fct_luxury_loans') }}
    union all
    select 'fct_crm_support', 19603, count(*) from {{ ref('fct_crm_support') }}
    union all
    select 'fct_loans_portfolio', (select expected_rows from expected_snapshot), count(*)
    from {{ ref('fct_loans_portfolio') }}
)

select *
from row_counts
where actual_rows is distinct from expected_rows

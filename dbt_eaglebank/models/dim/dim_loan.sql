-- dim_loan: khoản vay bán lẻ.
-- Grain: 1 khoản vay.
-- Nguồn: stg_loan.

with loan as (
    select * from {{ source('staging', 'stg_loan') }}
)

select
    loan_id::varchar(20)                as loan_id,
    purpose::varchar(50)                as purpose,
    amount::decimal(14,2)               as amount,
    date::date                          as funded_date,
    duration::int                       as duration_months,
    payments::decimal(12,2)             as monthly_payment,
    -- chia cho 12.0 (không phải 12) để giữ phần lẻ
    (duration / 12.0)::decimal(4,1)     as duration_years
from loan

-- fct_luxury_loans: số tiền giải ngân và tình hình trả nợ của khoản vay cao cấp.
-- Grain: 1 khoản vay cao cấp (1.456 dòng).
-- Nguồn: stg_luxury_loan (dư nợ loan_balance đã được tính lại ở staging).

with luxury_loan as (
    select * from {{ source('staging', 'stg_luxury_loan') }}
)

select
    loan_id::varchar(20)                        as loan_id,
    -- ngày cấp vốn dạng số YYYYMMDD
    to_char(funded_date, 'YYYYMMDD')::int       as date_key,
    luxury_customer_id::varchar(20)             as luxury_customer_id,
    funded_amount::decimal(14,2)                as funded_amount,
    total_past_payments::int                    as past_payments_count,
    -- phần gốc đã trả = số tiền vay - dư nợ còn lại
    (funded_amount - loan_balance)::decimal(14,2) as total_paid_amount,
    loan_balance::decimal(14,2)                 as remaining_balance,
    -- tỷ lệ gốc đã trả trên số tiền vay (0 đến 1)
    ((funded_amount - loan_balance)
        / nullif(funded_amount, 0))::decimal(6,4) as repayment_progress_pct
from luxury_loan

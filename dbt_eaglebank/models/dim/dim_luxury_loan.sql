-- dim_luxury_loan: khoản vay cao cấp và nhóm tỷ lệ vay trên giá trị tài sản.
-- Grain: 1 khoản vay cao cấp (1.456 dòng).
-- Nguồn: stg_luxury_loan.

with luxury_loan as (
    select * from {{ source('staging', 'stg_luxury_loan') }}
),

-- ltv (loan-to-value) = số tiền vay / giá trị tài sản; tài sản bằng 0 thì NULL
loan_with_ltv as (
    select
        *,
        funded_amount / nullif(property_value, 0) as ltv
    from luxury_loan
)

select
    loan_id::varchar(20)                as loan_id,
    purpose::varchar(50)                as purpose,
    (duration_years * 12)::int          as duration_months,
    payments::decimal(12,2)             as monthly_payment,
    duration_years::decimal(4,1)        as duration_years,
    interest_rate::decimal(8,6)         as interest_rate,
    -- phân nhóm ltv: dưới 0.80 / từ 0.80 đến dưới 0.90 / từ 0.90 trở lên
    (case
        when ltv is null then 'Unknown'
        when ltv < 0.80 then '<80%'
        when ltv < 0.90 then '80-90%'
        else '>90%'
    end)::varchar(25)                   as ltv_bucket
from loan_with_ltv

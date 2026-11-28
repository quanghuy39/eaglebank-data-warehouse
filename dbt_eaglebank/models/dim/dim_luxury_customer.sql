-- dim_luxury_customer: khách hàng vay cao cấp và nhóm thâm niên.
-- Grain: 1 khách hàng vay cao cấp (1.456 dòng).
-- Nguồn: stg_luxury_loan (mỗi khách đúng 1 khoản vay).

with luxury_loan as (
    select * from {{ source('staging', 'stg_luxury_loan') }}
)

select
    luxury_customer_id::varchar(20)     as luxury_customer_id,
    employment_length::smallint         as employment_length,
    -- phân nhóm theo số năm công tác; giá trị dưới 1 sẽ ra NULL và bị test bắt
    (case
        when employment_length is null then 'Unknown'
        when employment_length between 1 and 3 then '1-3 yrs'
        when employment_length between 4 and 9 then '4-9 yrs'
        when employment_length >= 10 then '10+ yrs'
    end)::varchar(20)                   as employment_group
from luxury_loan

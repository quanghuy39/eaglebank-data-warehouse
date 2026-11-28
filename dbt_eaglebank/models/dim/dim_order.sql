-- dim_order: lệnh chi định kỳ.
-- Grain: 1 lệnh chi.
-- Nguồn: stg_order (giữ nguyên cấu trúc, chỉ ép kiểu).

with orders as (
    select * from {{ source('staging', 'stg_order') }}
)

select
    order_id::int               as order_id,
    account_id::varchar(20)     as account_id,
    bank_to::varchar(40)        as bank_to,
    account_to::varchar(8)      as account_to,
    amount::decimal(12,2)       as amount,
    k_symbol::varchar(30)       as k_symbol,
    first_exec_date::date       as first_exec_date,
    last_exec_date::date        as last_exec_date,
    n_exec::int                 as n_exec,
    is_active::boolean          as is_active
from orders

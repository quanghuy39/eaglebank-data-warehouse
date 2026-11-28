-- dim_trans_type: loại giao dịch và kênh giao dịch (channel_type).
-- Grain: 1 tổ hợp (type, operation, k_symbol) (14 dòng).
-- Nguồn: seed seed_trans_type (bảng "Định nghĩa channel_type" trong đặc tả).

with trans_type as (
    select distinct
        type,
        operation,
        k_symbol,
        channel_type
    from {{ ref('seed_trans_type') }}
)

select
    -- khóa thay thế: đánh số 1, 2, 3... theo thứ tự của tổ hợp
    (row_number() over (order by type, operation, k_symbol))::int as trans_type_key,
    type::varchar(20)           as type,
    operation::varchar(50)      as operation,
    k_symbol::varchar(50)       as k_symbol,
    channel_type::varchar(20)   as channel_type
from trans_type

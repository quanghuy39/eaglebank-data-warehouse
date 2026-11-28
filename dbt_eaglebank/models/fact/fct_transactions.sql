-- fct_transactions: giao dịch trên tài khoản.
-- Grain: 1 giao dịch (1.056.320 dòng).
-- Nguồn: stg_trans; tra khách hàng, địa bàn từ staging; khóa loại giao dịch từ dim_trans_type.
-- Mỗi LEFT JOIN bên dưới khớp tối đa 1 dòng nên không làm tăng số dòng.

with trans as (
    select * from {{ source('staging', 'stg_trans') }}
),

-- staging chỉ còn chủ tài khoản (Owner): mỗi tài khoản đúng 1 dòng
disposition as (
    select * from {{ source('staging', 'stg_disposition') }}
),

account as (
    select * from {{ source('staging', 'stg_account') }}
),

client as (
    select * from {{ source('staging', 'stg_client') }}
),

trans_type as (
    select * from {{ ref('dim_trans_type') }}
)

select
    trans.trans_id::varchar(20)             as trans_id,
    -- ngày giao dịch dạng số YYYYMMDD, nối với dim_date
    to_char(trans.date, 'YYYYMMDD')::int    as date_key,
    trans.account_id::varchar(20)           as account_id,
    -- khách hàng là chủ của tài khoản
    disposition.client_id::varchar(20)      as client_id,
    -- địa bàn nơi mở tài khoản
    account.district_id::int                as district_id,
    -- khóa lấy từ dim theo đủ 3 cột của tổ hợp
    trans_type.trans_type_key::int          as trans_type_key,
    -- NULL nếu giao dịch không thuộc lệnh chi nào
    trans.order_id::int                     as order_id,
    trans.bank::varchar(50)                 as bank_counterparty,
    trans.amount::decimal(12,2)             as amount,
    trans.balance::decimal(12,2)            as balance,
    -- tuổi tại ngày giao dịch, lấy phần nguyên
    floor((trans.date - client.fulldate) / 365.25)::int as customer_age
from trans
left join disposition
    on disposition.account_id = trans.account_id
left join account
    on account.account_id = trans.account_id
left join client
    on client.client_id = disposition.client_id
left join trans_type
    on trans_type.type = trans.type
    and trans_type.operation = trans.operation
    and trans_type.k_symbol = trans.k_symbol

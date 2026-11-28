-- dim_retail_customer: khách hàng bán lẻ, kèm cờ có khoản vay / có thẻ.
-- Grain: 1 khách hàng.
-- Nguồn: stg_client; cờ suy ra từ stg_disposition, stg_loan, stg_card.

with client as (
    select * from {{ source('staging', 'stg_client') }}
),

disposition as (
    select * from {{ source('staging', 'stg_disposition') }}
),

loan as (
    select * from {{ source('staging', 'stg_loan') }}
),

card as (
    select * from {{ source('staging', 'stg_card') }}
),

-- khách hàng có ít nhất một khoản vay: khoản vay gắn với tài khoản
clients_with_loan as (
    select distinct disposition.client_id
    from disposition
    inner join loan on loan.account_id = disposition.account_id
),

-- khách hàng có ít nhất một thẻ: thẻ gắn với disp_id
clients_with_card as (
    select distinct disposition.client_id
    from disposition
    inner join card on card.disp_id = disposition.disp_id
)

select
    client.client_id::varchar(20)   as client_id,
    client.sex::varchar(10)         as sex,
    client.fulldate::date           as birth_date,
    client.city::varchar(100)       as city,
    client.state::varchar(10)       as state,
    -- true nếu tìm thấy khách trong danh sách tương ứng ở trên
    (clients_with_loan.client_id is not null)::boolean as has_loan,
    (clients_with_card.client_id is not null)::boolean as has_card
from client
left join clients_with_loan
    on clients_with_loan.client_id = client.client_id
left join clients_with_card
    on clients_with_card.client_id = client.client_id

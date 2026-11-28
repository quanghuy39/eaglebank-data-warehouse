-- dim_account: tài khoản, gộp phẳng thông tin thẻ, khoản vay và lệnh chi.
-- Grain: 1 tài khoản (4.500 dòng).
-- Nguồn: stg_account, stg_disposition, stg_card, stg_loan, stg_order.
-- Mỗi tài khoản hiện có tối đa 1 thẻ. Nếu sau này có tài khoản 2 thẻ,
-- dòng sẽ bị nhân đôi và test unique của account_id báo lỗi.

with account as (
    select * from {{ source('staging', 'stg_account') }}
),

disposition as (
    select * from {{ source('staging', 'stg_disposition') }}
),

card as (
    select * from {{ source('staging', 'stg_card') }}
),

loan as (
    select * from {{ source('staging', 'stg_loan') }}
),

orders as (
    select * from {{ source('staging', 'stg_order') }}
),

-- thẻ của từng tài khoản: account -> disposition -> card
account_card as (
    select
        disposition.account_id,
        card.type   as card_type,
        card.date   as card_issued_date
    from disposition
    inner join card on card.disp_id = disposition.disp_id
),

-- các tài khoản có khoản vay (distinct để không nhân dòng)
loan_account as (
    select distinct account_id
    from loan
),

-- số lệnh chi còn hoạt động của từng tài khoản
active_order as (
    select
        account_id,
        count(*) as active_orders_count
    from orders
    where is_active
    group by account_id
)

select
    account.account_id::varchar(20)         as account_id,
    account.frequency::varchar(40)          as statement_frequency,
    -- phí sao kê dự kiến theo tần suất; Unknown thì NULL
    (case account.frequency
        when 'Monthly Issuance' then 14.60
        when 'Weekly Issuance' then 30.00
        when 'Issuance After Transaction' then 100.00
    end)::decimal(10,2)                     as expected_statement_fee,
    account.created_date::date              as created_date,
    -- số tháng lịch từ ngày mở đến 12/2018: (2018*12 + 12) - (năm*12 + tháng)
    (
        (2018 * 12 + 12)
        - (extract(year from account.created_date) * 12
           + extract(month from account.created_date))
    )::int                                  as account_tenure_months_2018,
    -- tài khoản không có thẻ: card_type = 'No Card', ngày phát hành NULL
    coalesce(account_card.card_type, 'No Card')::varchar(30) as card_type,
    account_card.card_issued_date::date     as card_issued_date,
    (loan_account.account_id is not null)::boolean           as has_retail_loan,
    -- không có lệnh nào đang hoạt động thì là 0
    coalesce(active_order.active_orders_count, 0)::int       as active_orders_count
from account
left join account_card
    on account_card.account_id = account.account_id
left join loan_account
    on loan_account.account_id = account.account_id
left join active_order
    on active_order.account_id = account.account_id

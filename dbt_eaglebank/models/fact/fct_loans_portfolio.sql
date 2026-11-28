-- fct_loans_portfolio: tình trạng trả nợ của khoản vay bán lẻ vào cuối mỗi tháng.
-- Grain: 1 khoản vay x 1 tháng, từ tháng giải ngân tới 12/2018
--        (kể cả các tháng sau khi hết hợp đồng).
-- Nguồn: stg_loan, stg_trans (giao dịch 'Loan Payment'), stg_disposition, stg_client.
-- Các số đo là lũy kế: khi tổng hợp phải lọc đúng 1 date_key.

with loan as (
    select * from {{ source('staging', 'stg_loan') }}
),

disposition as (
    select * from {{ source('staging', 'stg_disposition') }}
),

client as (
    select * from {{ source('staging', 'stg_client') }}
),

-- các giao dịch trả nợ
payment as (
    select
        account_id,
        date as payment_date,
        amount
    from {{ source('staging', 'stg_trans') }}
    where k_symbol = 'Loan Payment'
),

-- nhân mỗi khoản vay thành nhiều dòng, mỗi tháng 1 dòng
loan_month as (
    select
        loan.loan_id,
        loan.account_id,
        loan.district_id,
        loan.date       as loan_date,
        loan.amount     as loan_amount,
        loan.duration,
        loan.payments   as monthly_payment,
        -- ngày cuối tháng = ngày đầu tháng + 1 tháng - 1 ngày
        (month_start + interval '1 month' - interval '1 day')::date as snapshot_date
    from loan
    cross join lateral generate_series(
        date_trunc('month', loan.date::timestamp),
        timestamp '2018-12-01',
        interval '1 month'
    ) as month_start
),

-- cộng dồn giao dịch trả nợ từ ngày giải ngân tới ngày snapshot
payment_to_date as (
    select
        loan_month.loan_id,
        loan_month.snapshot_date,
        count(payment.account_id)           as past_payments_count,
        coalesce(sum(payment.amount), 0)    as total_paid_amount
    from loan_month
    left join payment
        on payment.account_id = loan_month.account_id
        and payment.payment_date >= loan_month.loan_date
        and payment.payment_date <= loan_month.snapshot_date
    group by loan_month.loan_id, loan_month.snapshot_date
),

-- số tháng đã vay: tháng lịch, không vượt quá thời hạn hợp đồng
snapshot as (
    select
        loan_month.*,
        payment_to_date.past_payments_count,
        payment_to_date.total_paid_amount,
        least(
            (extract(year from loan_month.snapshot_date) * 12
             + extract(month from loan_month.snapshot_date))
            - (extract(year from loan_month.loan_date) * 12
               + extract(month from loan_month.loan_date)),
            loan_month.duration
        )::int as month_on_book
    from loan_month
    inner join payment_to_date
        on payment_to_date.loan_id = loan_month.loan_id
        and payment_to_date.snapshot_date = loan_month.snapshot_date
),

-- số tiền phải trả tới kỳ này và số tiền còn nợ (cho phép lệch 50)
measure as (
    select
        *,
        monthly_payment * month_on_book as needed_payment_amount,
        case
            when total_paid_amount + 50 >= loan_amount then 0
            else loan_amount - total_paid_amount
        end as remaining_balance
    from snapshot
)

select
    -- khóa ghép <loan_id>_<date_key>
    (measure.loan_id || '_' || to_char(measure.snapshot_date, 'YYYYMMDD'))::varchar(30)
                                                as loan_snapshot_key,
    measure.loan_id::varchar(20)                as loan_id,
    to_char(measure.snapshot_date, 'YYYYMMDD')::int as date_key,
    disposition.client_id::varchar(20)          as client_id,
    -- địa bàn ghi trên khoản vay
    measure.district_id::int                    as district_id,
    measure.month_on_book::int                  as month_on_book,
    measure.past_payments_count::int            as past_payments_count,
    measure.needed_payment_amount::decimal(14,2) as needed_payment_amount,
    measure.total_paid_amount::decimal(14,2)    as total_paid_amount,
    -- A, B: đã hết hợp đồng (trả đủ / thiếu). C, D: còn hợp đồng (trả đủ / thiếu)
    (case
        when month_on_book >= duration and total_paid_amount + 50 >= loan_amount then 'A'
        when month_on_book >= duration and total_paid_amount + 50 < loan_amount then 'B'
        when month_on_book < duration and total_paid_amount + 50 >= needed_payment_amount then 'C'
        when month_on_book < duration and total_paid_amount + 50 < needed_payment_amount then 'D'
    end)::varchar(20)                           as status_code,
    measure.remaining_balance::decimal(14,2)    as remaining_balance,
    -- tỷ lệ đã trả trên số tiền vay (0 đến 1)
    ((measure.loan_amount - measure.remaining_balance)
        / nullif(measure.loan_amount, 0))::decimal(6,4) as repayment_progress_pct,
    -- tuổi tại ngày snapshot, lấy phần nguyên
    floor((measure.snapshot_date - client.fulldate) / 365.25)::int as customer_age
from measure
left join disposition
    on disposition.account_id = measure.account_id
left join client
    on client.client_id = disposition.client_id

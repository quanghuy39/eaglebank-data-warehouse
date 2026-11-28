-- total_paid_amount là số lũy kế nên không được giảm khi date_key tăng.
-- Test đạt khi truy vấn không trả về dòng nào.

with monthly as (
    select
        loan_id,
        date_key,
        total_paid_amount,
        -- giá trị của tháng liền trước trong cùng khoản vay
        lag(total_paid_amount) over (
            partition by loan_id
            order by date_key
        ) as previous_total_paid_amount
    from {{ ref('fct_loans_portfolio') }}
)

select *
from monthly
where total_paid_amount < previous_total_paid_amount

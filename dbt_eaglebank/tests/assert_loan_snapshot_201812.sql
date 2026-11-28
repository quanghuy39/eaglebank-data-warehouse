-- Kỳ cuối 31/12/2018 phải có đúng 682 dòng, mỗi khoản vay 1 dòng.
-- Test đạt khi truy vấn không trả về dòng nào.

select
    count(*)                as row_count,
    count(distinct loan_id) as loan_count
from {{ ref('fct_loans_portfolio') }}
where date_key = 20181231
-- 682 dòng và 682 khoản vay khác nhau nghĩa là mỗi khoản vay đúng 1 dòng
having count(*) <> 682
    or count(distinct loan_id) <> 682

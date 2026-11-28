-- dim_crm_issue: loại vấn đề khiếu nại.
-- Grain: 1 tổ hợp (product, sub_product, issue) (57 dòng).
-- Nguồn: stg_crm_events.

with crm_issue as (
    select distinct
        product,
        sub_product,
        issue
    from {{ source('staging', 'stg_crm_events') }}
)

select
    -- khóa thay thế: đánh số theo thứ tự của tổ hợp
    (row_number() over (order by product, sub_product, issue))::int as crm_issue_key,
    product::varchar(50)        as product,
    sub_product::varchar(80)    as sub_product,
    issue::varchar(150)         as issue
from crm_issue

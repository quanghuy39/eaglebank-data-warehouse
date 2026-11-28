-- dim_crm_channel: kênh tiếp nhận khiếu nại và cách phản hồi.
-- Grain: 1 tổ hợp (submitted_via, company_response, timely_response,
--        consumer_disputed) (136 dòng).
-- Nguồn: stg_crm_events.

with crm_channel as (
    select distinct
        submitted_via,
        company_response_to_consumer,
        timely_response,
        consumer_disputed
    from {{ source('staging', 'stg_crm_events') }}
)

select
    -- khóa thay thế: đánh số theo thứ tự của tổ hợp
    (row_number() over (
        order by submitted_via, company_response_to_consumer,
                 timely_response, consumer_disputed
    ))::int                                     as crm_channel_key,
    submitted_via::varchar(30)                  as submitted_via,
    -- đổi tên cho gọn
    company_response_to_consumer::varchar(80)   as company_response,
    timely_response::varchar(10)                as timely_response,
    consumer_disputed::varchar(10)              as consumer_disputed
from crm_channel

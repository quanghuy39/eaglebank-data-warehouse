-- fct_crm_support: hồ sơ khiếu nại, kèm cuộc gọi hỗ trợ nếu có.
-- Grain: 1 khiếu nại (19.603 dòng).
-- Nguồn: stg_crm_events LEFT JOIN stg_call_center; district_id từ stg_client;
--        khóa vấn đề và kênh từ dim_crm_issue, dim_crm_channel.

with complaint as (
    select * from {{ source('staging', 'stg_crm_events') }}
),

-- cuộc gọi không có complaint_id thì bỏ (mỗi khiếu nại tối đa 1 cuộc gọi)
call_log as (
    select *
    from {{ source('staging', 'stg_call_center') }}
    where complaint_id is not null
),

client as (
    select * from {{ source('staging', 'stg_client') }}
),

crm_issue as (
    select * from {{ ref('dim_crm_issue') }}
),

crm_channel as (
    select * from {{ ref('dim_crm_channel') }}
)

select
    complaint.complaint_id::varchar(20)                     as complaint_id,
    -- ngày nhận và ngày gửi sang ngân hàng, dạng YYYYMMDD
    to_char(complaint.date_received, 'YYYYMMDD')::int       as date_received_key,
    to_char(complaint.date_sent_to_company, 'YYYYMMDD')::int as date_sent_key,
    complaint.client_id::varchar(20)                        as client_id,
    -- địa bàn của khách hàng
    client.district_id::int                                 as district_id,
    crm_issue.crm_issue_key::int                            as crm_issue_key,
    crm_channel.crm_channel_key::int                        as crm_channel_key,
    -- 3 cột cuộc gọi: NULL nếu khiếu nại không có cuộc gọi
    call_log.call_id::int                                   as call_id,
    call_log.priority::smallint                             as call_priority,
    call_log.server::varchar(50)                            as call_agent,
    -- các cờ 0/1
    (case when complaint.timely_response = 'Yes' then 1 else 0 end)::smallint
                                                            as is_timely_response,
    (case when complaint.consumer_disputed = 'Yes' then 1 else 0 end)::smallint
                                                            as is_consumer_disputed,
    (case when call_log.call_id is not null then 1 else 0 end)::smallint
                                                            as has_call_log,
    -- số ngày từ lúc nhận tới lúc gửi; ngày gửi trước ngày nhận thì NULL
    (case
        when complaint.date_sent_to_company >= complaint.date_received
            then complaint.date_sent_to_company - complaint.date_received
    end)::int                                               as response_lag_days,
    -- 1 nếu dữ liệu bất thường: ngày gửi trước ngày nhận
    (case when complaint.date_sent_to_company < complaint.date_received then 1 else 0 end)::smallint
                                                            as is_date_anomaly,
    -- thời lượng cuộc gọi đổi ra giây
    extract(epoch from call_log.ser_time)::int              as call_handle_seconds
from complaint
left join call_log
    on call_log.complaint_id = complaint.complaint_id
left join client
    on client.client_id = complaint.client_id
left join crm_issue
    on crm_issue.product = complaint.product
    and crm_issue.sub_product = complaint.sub_product
    and crm_issue.issue = complaint.issue
-- ở dim cột company_response_to_consumer có tên company_response
left join crm_channel
    on crm_channel.submitted_via = complaint.submitted_via
    and crm_channel.company_response = complaint.company_response_to_consumer
    and crm_channel.timely_response = complaint.timely_response
    and crm_channel.consumer_disputed = complaint.consumer_disputed

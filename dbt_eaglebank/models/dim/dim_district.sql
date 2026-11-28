-- dim_district: địa bàn (quận/thành phố).
-- Grain: 1 quận/thành phố (77 dòng).
-- Nguồn: stg_district.

with district as (
    select * from {{ source('staging', 'stg_district') }}
)

select
    district_id::int            as district_id,
    city::varchar(100)          as city,
    state_name::varchar(100)    as state_name,
    state_abbrev::varchar(10)   as state_abbrev,
    -- sửa lỗi nguồn: Indianapolis và Chicago bị ghi sai vùng
    (case
        when city in ('Indianapolis', 'Chicago') then 'Midwest'
        else region
    end)::varchar(50)           as region,
    division::varchar(50)       as division
from district

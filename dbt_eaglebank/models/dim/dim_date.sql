-- dim_date: bảng lịch dùng chung cho các fact (nối qua date_key).
-- Grain: 1 ngày, từ 2011-01-01 đến 2018-12-31 (2.922 dòng).
-- Nguồn: không đọc staging, tự sinh bằng generate_series của PostgreSQL.

with calendar as (
    select day_value::date as full_date
    from generate_series(
        timestamp '2011-01-01',
        timestamp '2018-12-31',
        interval '1 day'
    ) as day_value
)

select
    -- ngày dạng số YYYYMMDD, vd 20181231
    to_char(full_date, 'YYYYMMDD')::int                 as date_key,
    full_date::date                                     as full_date,
    extract(year from full_date)::smallint              as year,
    extract(quarter from full_date)::smallint           as quarter,
    -- "Q" trong ngoặc kép là chữ Q, Q phía sau là số quý
    to_char(full_date, 'YYYY-"Q"Q')::varchar(7)         as year_quarter,
    extract(month from full_date)::smallint             as month,
    -- FM bỏ khoảng trắng thừa mà to_char chèn thêm vào tên tháng, tên thứ
    to_char(full_date, 'FMMonth')::varchar(12)          as month_name,
    to_char(full_date, 'YYYY-MM')::varchar(7)           as year_month,
    extract(day from full_date)::smallint               as day,
    -- chuẩn ISO: 1 = Thứ Hai, ..., 7 = Chủ nhật
    extract(isodow from full_date)::smallint            as day_of_week,
    to_char(full_date, 'FMDay')::varchar(12)            as day_name,
    (extract(isodow from full_date) in (6, 7))::boolean as is_weekend,
    -- ngày cuối tháng: ngày hôm sau đã sang tháng khác
    (extract(month from full_date + 1)
        <> extract(month from full_date))::boolean      as is_month_end
from calendar

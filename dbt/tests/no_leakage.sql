{{ config(tags=['publish']) }}
with daily as (
    select team, date, min(before) first_rating, max(before) last_rating,
           sum(change) movement, min(day_end) low_end, max(day_end) high_end
    from {{ ref('strength') }} group by team, date
), checked as (
    select *, lag(high_end,1,1500.0) over (partition by team order by date) as expected
    from daily
)
select * from checked
where first_rating <> last_rating or low_end <> high_end
   or abs(expected-first_rating)>1e-9 or abs(expected+movement-high_end)>1e-9

{{ config(tags=['clean']) }}
select date, home, away
from {{ ref('int_matches') }}
group by date, home, away
having count(*) > 1

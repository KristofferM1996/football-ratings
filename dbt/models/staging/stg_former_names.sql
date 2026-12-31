with teams as (
    select home as team from {{ ref('int_matches') }}
    union
    select away as team from {{ ref('int_matches') }}
)
select f.line, f.current as team, f.former, try_cast(f.start_date as date) as start_date,
    try_cast(f.end_date as date) as end_date,
    case when t.team is null or f.former is null
        or try_cast(f.start_date as date) is null or try_cast(f.end_date as date) is null
        or cast(try_cast(f.start_date as date) as string) <> f.start_date
        or cast(try_cast(f.end_date as date) as string) <> f.end_date
        or f.start_date > f.end_date then 'Invalid name or interval' end as reason
from {{ source('landing','raw_former_names') }} f
left join teams t on t.team = f.current

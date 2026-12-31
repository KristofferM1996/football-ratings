with checked as (
    select *,
        try_cast(date as date) as played_on,
        count(*) over (partition by date, home_team, away_team) as key_count
    from {{ source('landing', 'raw_results') }}
)
select
    line, played_on as date, home_team as home, away_team as away,
    try_cast(home_score as int) as hg, try_cast(away_score as int) as ag,
    cast(neutral = 'TRUE' as int) as neutral, tournament, city, country,
    case
        when played_on is null or cast(played_on as string) <> date then 'Invalid date'
        when home_team is null or away_team is null or tournament is null
          or city is null or country is null then 'Missing field'
        when home_team = away_team then 'Same team'
        when neutral is null or neutral not in ('TRUE', 'FALSE') then 'Invalid venue'
        when home_score is null or away_score is null
          or not (home_score rlike '^[0-9]+$') or not (away_score rlike '^[0-9]+$')
          or try_cast(home_score as int) is null or try_cast(away_score as int) is null
          then 'Invalid score'
        when key_count > 1 then 'Repeated match key'
    end as reason
from checked

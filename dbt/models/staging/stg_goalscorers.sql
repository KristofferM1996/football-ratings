select g.line, m.line as match_line, g.team, g.scorer, try_cast(g.minute as int) as minute,
    g.own_goal, g.penalty, g.assist,
    case when m.line is null or g.team is null or g.team not in (m.home,m.away)
       or not (g.minute rlike '^[0-9]+$') or g.own_goal is null or g.penalty is null
       or g.own_goal not in ('TRUE','FALSE') or g.penalty not in ('TRUE','FALSE')
       then 'Missing match or invalid goal field' end as reason
from {{ source('landing','raw_goalscorers') }} g
left join {{ ref('int_matches') }} m on g.date = cast(m.date as string)
    and g.home_team = m.home and g.away_team = m.away

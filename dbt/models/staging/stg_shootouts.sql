select s.line, m.line as match_line, s.winner, s.first_shooter,
    case when m.line is null then 'No matching fixture'
         when m.hg <> m.ag then 'Shootout with non-draw'
         when s.winner is null or s.winner not in (m.home,m.away)
           or s.first_shooter not in (m.home,m.away) then 'Invalid shootout team'
    end as reason
from {{ source('landing','raw_shootouts') }} s
left join {{ ref('int_matches') }} m on s.date = cast(m.date as string)
    and s.home_team = m.home and s.away_team = m.away

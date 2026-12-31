select team, count(*) as games, max(date) as last_played, max_by(day_end,date) as elo
from {{ ref('strength') }} group by team

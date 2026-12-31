select tournament, min(date) as first_played, max(date) as last_played, count(*) as games
from {{ ref('int_matches') }} group by tournament

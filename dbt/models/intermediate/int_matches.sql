select line, date, home, away, hg, ag, neutral, tournament, city, country
from {{ ref('stg_results') }}
where reason is null

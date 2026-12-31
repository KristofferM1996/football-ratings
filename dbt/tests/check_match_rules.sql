{{ config(tags=['clean']) }}
select *
from {{ ref('int_matches') }}
where home is null or away is null or date is null or home = away
   or hg is null or ag is null or hg < 0 or ag < 0
   or tournament is null or neutral is null or neutral not in (0,1)
   or city is null or country is null

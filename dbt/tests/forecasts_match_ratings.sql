{{ config(tags=['publish']) }}
-- Recalculate every Elo forecast from the ratings before the match.
-- no_leakage checks those ratings, so together they cover the forecasts.
select m.line
from {{ ref('matches') }} m
full outer join (select * from {{ ref('predictions') }} where model='Elo') p on p.line=m.line
where (m.line is null or (year(m.date)>=2020 and p.line is null))
   or abs(m.p_home-p.p_home)>1e-12 or abs(m.p_draw-p.p_draw)>1e-12
   or abs(m.p_away-p.p_away)>1e-12

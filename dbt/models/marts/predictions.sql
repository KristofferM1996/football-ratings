SELECT m.line, m.date, tournament, home, away, hg, ag, neutral,
       model, actual, p_home, p_draw, p_away,
       CASE actual WHEN 0 THEN p_home WHEN 1 THEN p_draw ELSE p_away END AS observed_p,
       -ln(observed_p) loss,
       cast(actual=case greatest(p_home,p_draw,p_away) when p_home then 0 when p_draw then 1 else 2 end as int) hit,
       (p_home-cast(actual=0 as int))*(p_home-cast(actual=0 as int))
       + (p_draw-cast(actual=1 as int))*(p_draw-cast(actual=1 as int))
       + (p_away-cast(actual=2 as int))*(p_away-cast(actual=2 as int)) AS brier
FROM {{ ref('int_matches') }} m JOIN {{ source('python','elo_forecasts') }} USING(line)

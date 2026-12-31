SELECT h.team, m.date, m.line, m.tournament,
       CASE WHEN team=home THEN away ELSE home END opponent,
       CASE WHEN neutral=1 THEN 'Neutral' WHEN team=home THEN 'Home' ELSE 'Away' END venue,
       CASE WHEN team=home THEN hg ELSE ag END goals_for,
       CASE WHEN team=home THEN ag ELSE hg END goals_against,
       h.before, h.change, h.day_end,
       CASE WHEN team=home THEN p_home ELSE p_away END p_win,
       p_draw, CASE WHEN team=home THEN p_away ELSE p_home END p_loss
FROM {{ source('python','elo_history') }} h JOIN {{ ref('int_matches') }} m USING(line)
LEFT JOIN {{ source('python','elo_forecasts') }} f ON f.line=m.line AND f.model='Elo'

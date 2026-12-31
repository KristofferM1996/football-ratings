WITH outcomes AS (
    SELECT model, 'Home' outcome, p_home p, actual=0 happened FROM {{ source('python','elo_forecasts') }}
    UNION ALL SELECT model, 'Draw', p_draw, actual=1 FROM {{ source('python','elo_forecasts') }}
    UNION ALL SELECT model, 'Away', p_away, actual=2 FROM {{ source('python','elo_forecasts') }}
)
SELECT model, outcome, least(9,cast(p*10 AS INTEGER))*10 lower_pct,
       count(*) games, avg(p) predicted, avg(cast(happened as double)) observed,
       avg(p)-avg(cast(happened as double)) bias
FROM outcomes GROUP BY model, outcome, lower_pct

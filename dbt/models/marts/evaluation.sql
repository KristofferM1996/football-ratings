WITH slices AS (
    SELECT 'Overall' segment, * FROM {{ ref('predictions') }}
    UNION ALL SELECT cast(year(date) as string), * FROM {{ ref('predictions') }}
    UNION ALL SELECT CASE neutral WHEN 1 THEN 'Neutral' ELSE 'Home ground' END, *
              FROM {{ ref('predictions') }}
    UNION ALL SELECT 'World Cup 2026', * FROM {{ ref('predictions') }}
              WHERE tournament='FIFA World Cup' AND year(date)=2026
)
SELECT segment, model, count(*) games, sum(hit) correct,
       avg(hit) accuracy, avg(loss) log_loss, avg(brier) brier_score
FROM slices GROUP BY segment, model

-- Group forecasts by the highest predicted probability before observing the score.
-- Keep the model's tie order. The chosen Elo configuration never favours a draw.
CREATE VIEW favourite_checks AS
WITH picks AS (
    SELECT line, date, home, away, hg, ag, actual, observed_p,
           max(p_home, p_draw, p_away) AS confidence,
           CASE WHEN p_home >= p_away THEN home ELSE away END AS favourite,
           p_draw, hit
    FROM predictions WHERE model = 'Elo'
)
SELECT *, min(9, cast(confidence * 10 AS INTEGER)) * 10 AS lower_pct
FROM picks;

CREATE VIEW confidence_bands AS
SELECT lower_pct, count(*) AS games, sum(hit) AS wins,
       sum(actual=1) AS draws, sum(hit=0 AND actual<>1) AS defeats,
       avg(confidence) AS predicted, avg(hit) AS observed,
       sum(confidence) AS expected_wins, sum(p_draw) AS expected_draws
FROM favourite_checks
GROUP BY lower_pct;

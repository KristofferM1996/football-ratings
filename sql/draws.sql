-- Exploratory extension of the frozen Elo model. Keep its conditional win odds.
-- A day is the smallest time unit. RANGE excludes ALL fixtures on that day.
CREATE TABLE tempo AS
WITH appearances AS (
    SELECT team, line, date, hg+ag goals FROM history JOIN matches USING(line)
)
SELECT team,line,
       (coalesce(sum(goals) OVER prior,0)+13.0)/(count(*) OVER prior+5) AS goals_per_game
FROM appearances
WINDOW prior AS (PARTITION BY team ORDER BY julianday(date)
                 RANGE BETWEEN 730 PRECEDING AND 1 PRECEDING);
CREATE UNIQUE INDEX tempo_key ON tempo(line,team);

CREATE TABLE draw_inputs AS
WITH features AS (
    SELECT m.line, date, hg=ag AS drawn, hg>ag AS won,
           tournament='Friendly' AS friendly,
           (th.goals_per_game+ta.goals_per_game)/2 AS tempo,
           h.before-a.before+(1-neutral)*(SELECT bonus FROM validation ORDER BY loss,k,bonus,draw LIMIT 1) AS gap
    FROM matches m
    JOIN history h ON h.line=m.line AND h.team=m.home
    JOIN history a ON a.line=m.line AND a.team=m.away
    JOIN tempo th ON th.line=m.line AND th.team=m.home
    JOIN tempo ta ON ta.line=m.line AND ta.team=m.away
), groups AS (
    SELECT *, min(6,cast(abs(gap)/100 AS INTEGER)) AS gap_band,
           CASE WHEN tempo<2.25 THEN 0 WHEN tempo<2.75 THEN 1
                WHEN tempo<3.25 THEN 2 ELSE 3 END AS pace_band,
           pow(10,gap/400.0) AS strength
    FROM features
)
SELECT *, (SELECT draw FROM validation ORDER BY loss,k,bonus,draw LIMIT 1)*sqrt(strength)/(1+strength+(SELECT draw FROM validation ORDER BY loss,k,bonus,draw LIMIT 1)*sqrt(strength)) AS original,
       count(*) OVER peers AS previous_games,
       coalesce(sum(drawn) OVER peers,0) AS previous_draws
FROM groups
WINDOW peers AS (PARTITION BY friendly,gap_band,pace_band ORDER BY date
                 GROUPS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING);

CREATE VIEW draw_trials AS
WITH grid(prior) AS (VALUES (10),(50),(200),(1000)),
estimates AS (
    SELECT prior,drawn,(previous_draws+prior*original)/(previous_games+prior) AS p
    FROM draw_inputs CROSS JOIN grid WHERE date>='2010-01-01' AND date<'2020-01-01'
)
SELECT prior,count(*) games,avg(-ln(CASE WHEN drawn THEN p ELSE 1-p END)) draw_loss
FROM estimates GROUP BY prior;

CREATE TABLE draw_replay AS
WITH adjusted AS (
    SELECT *, (previous_draws+prior*original)/(previous_games+prior) AS revised
    FROM draw_inputs CROSS JOIN (SELECT prior FROM draw_trials ORDER BY draw_loss,prior LIMIT 1)
    WHERE date>='2020-01-01'
)
SELECT line,date,drawn,tempo,gap,prior,previous_games,previous_draws,original,revised,
       (1-revised)*strength/(1+strength) AS home_p,
       (1-revised)/(1+strength) AS away_p,
       CASE WHEN drawn THEN revised WHEN won THEN (1-revised)*strength/(1+strength)
            ELSE (1-revised)/(1+strength) END AS observed_p
FROM adjusted;

CREATE VIEW draw_summary AS
WITH variants AS (
    SELECT line,date,drawn,'Elo' AS model,original AS p,p_home AS h,p_away AS a,
           loss,hit FROM draw_replay JOIN scores USING(line) WHERE model='Elo'
    UNION ALL
    SELECT line,date,drawn,'Adaptive' AS model,revised,home_p,away_p,-ln(observed_p),
           actual=CASE max(home_p,revised,away_p) WHEN home_p THEN 0 WHEN revised THEN 1 ELSE 2 END
    FROM draw_replay JOIN scores USING(line) WHERE model='Elo'
), segments AS (
    SELECT 'Overall' AS period,* FROM variants
    UNION ALL SELECT substr(date,1,4),* FROM variants
)
SELECT period, model, count(*) games, avg(p) forecast, avg(drawn) observed,
       sum(p>h AND p>=a) picked, sum(p>h AND p>=a AND drawn) correct_draws,
       avg((p-drawn)*(p-drawn)) draw_brier, avg(loss) log_loss, sum(hit) correct
FROM segments GROUP BY period,model;

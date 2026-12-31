-- Every evaluation slice uses the same fixtures for all three models.
CREATE VIEW predictions AS
SELECT m.line, m.date, tournament, home, away, hg, ag, neutral,
       model, actual, p_home, p_draw, p_away,
       CASE actual WHEN 0 THEN p_home WHEN 1 THEN p_draw ELSE p_away END AS observed_p,
       loss, hit,
       (p_home-(actual=0))*(p_home-(actual=0))
       + (p_draw-(actual=1))*(p_draw-(actual=1))
       + (p_away-(actual=2))*(p_away-(actual=2)) AS brier
FROM matches m JOIN scores USING(line);

CREATE VIEW breakdown AS
WITH slices AS (
    SELECT 'Overall' segment, * FROM predictions
    UNION ALL SELECT substr(date,1,4), * FROM predictions
    UNION ALL SELECT CASE neutral WHEN 1 THEN 'Neutral' ELSE 'Home ground' END, *
              FROM predictions
    UNION ALL SELECT 'World Cup 2026', * FROM predictions
              WHERE tournament='FIFA World Cup' AND date LIKE '2026-%'
)
SELECT segment, model, count(*) games, sum(hit) correct,
       avg(hit) accuracy, avg(loss) log_loss, avg(brier) brier_score
FROM slices GROUP BY segment, model;

CREATE VIEW calibration AS
WITH outcomes AS (
    SELECT model, 'Home' outcome, p_home p, actual=0 happened FROM forecasts
    UNION ALL SELECT model, 'Draw', p_draw, actual=1 FROM forecasts
    UNION ALL SELECT model, 'Away', p_away, actual=2 FROM forecasts
)
SELECT model, outcome, min(9,cast(p*10 AS INTEGER))*10 lower_pct,
       count(*) games, avg(p) predicted, avg(happened) observed,
       avg(p)-avg(happened) bias
FROM outcomes GROUP BY model, outcome, lower_pct;

-- Only the holdout period has out-of-sample forecasts.
CREATE VIEW surprises AS
SELECT p.line, p.date, p.tournament, p.home, p.hg, p.ag, p.away, p.neutral,
       h.before home_elo, a.before away_elo, p.p_home, p.p_draw, p.p_away,
       p.observed_p, h.change home_change
FROM predictions p
JOIN history h ON h.line=p.line AND h.team=p.home
JOIN history a ON a.line=p.line AND a.team=p.away
WHERE model='Elo';

CREATE VIEW team_history AS
SELECT h.team, m.date, m.line, m.tournament,
       CASE WHEN team=home THEN away ELSE home END opponent,
       CASE WHEN neutral THEN 'Neutral' WHEN team=home THEN 'Home' ELSE 'Away' END venue,
       CASE WHEN team=home THEN hg ELSE ag END goals_for,
       CASE WHEN team=home THEN ag ELSE hg END goals_against,
       h.before, h.change, h.day_end,
       CASE WHEN team=home THEN p_home ELSE p_away END p_win,
       p_draw, CASE WHEN team=home THEN p_away ELSE p_home END p_loss
FROM history h JOIN matches m USING(line)
LEFT JOIN forecasts f ON f.line=m.line AND f.model='Elo';

CREATE VIEW audit AS
WITH records AS (
    SELECT 'results' source,line,date,home_team,away_team,home_score,away_score FROM results
    UNION ALL SELECT 'shootouts',line,date,home_team,away_team,NULL,NULL FROM shootouts
    UNION ALL SELECT 'goalscorers',line,date,home_team,away_team,NULL,NULL FROM goalscorers
    UNION ALL SELECT 'former_names',line,start_date,current,former,NULL,NULL FROM former_names
)
SELECT i.source,i.line,i.reason,r.date,r.home_team,r.away_team,
       coalesce(r.home_score,m.hg) hg,coalesce(r.away_score,m.ag) ag,
       CASE i.source WHEN 'results' THEN 'Excluded' ELSE 'Auxiliary only' END action
FROM issues i JOIN records r USING(source,line)
LEFT JOIN matches m ON (m.date,m.home,m.away)=(r.date,r.home_team,r.away_team);

CREATE VIEW completeness AS
SELECT 'goalscorers' source, 'scorer' field,count(*) records,count(*)-count(scorer) missing FROM goalscorers
UNION ALL SELECT 'goalscorers','minute',count(*),count(*)-count(minute) FROM goalscorers
UNION ALL SELECT 'goalscorers','assist',count(*),count(*)-count(assist) FROM goalscorers
UNION ALL SELECT 'shootouts','first_shooter',count(*),count(*)-count(first_shooter) FROM shootouts;

-- Paired comparison: both gains and regressions matter.
CREATE VIEW paired AS
SELECT b.model baseline, count(*) games,
       sum(e.hit AND NOT b.hit) elo_only, sum(b.hit AND NOT e.hit) baseline_only,
       sum(e.hit AND b.hit) both_correct, sum(NOT e.hit AND NOT b.hit) both_wrong,
       avg(b.loss-e.loss) loss_reduction
FROM scores e JOIN scores b USING(line)
WHERE e.model='Elo' AND b.model<>'Elo' GROUP BY b.model;

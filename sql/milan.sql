-- Run in the football_ratings schema. One row per model for this fixture.
SELECT r.line, r.home_team, r.away_team, p.hg, p.ag, p.model,
       round(100 * p.p_away, 2) AS norway_win_pct,
       round(h.before, 2) AS italy_before,
       round(a.before, 2) AS norway_before,
       round(a.change, 2) AS norway_change,
       round(a.day_end, 2) AS norway_close
FROM raw_results r
JOIN predictions p ON p.line = r.line
JOIN strength h ON h.line = r.line AND h.team = r.home_team
JOIN strength a ON a.line = r.line AND a.team = r.away_team
WHERE r.line = 48968
ORDER BY p.model

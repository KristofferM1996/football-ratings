SELECT p.line, p.date, p.tournament, p.home, p.hg, p.ag, p.away, p.neutral,
       h.before home_elo, a.before away_elo, p.p_home, p.p_draw, p.p_away,
       p.observed_p, h.change home_change
FROM {{ ref('predictions') }} p
JOIN {{ source('python','elo_history') }} h ON h.line=p.line AND h.team=p.home
JOIN {{ source('python','elo_history') }} a ON a.line=p.line AND a.team=p.away
WHERE model='Elo'

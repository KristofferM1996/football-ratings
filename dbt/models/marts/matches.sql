WITH experience AS (
    SELECT team,line,before,
           rank() OVER (PARTITION BY team ORDER BY date) - 1 AS prior
    FROM {{ ref('strength') }}
), settings AS (
    SELECT bonus,draw FROM {{ source('python','elo_validation') }} ORDER BY loss,k,bonus,draw LIMIT 1
), gaps AS (
    SELECT m.*,h.before home_elo,a.before away_elo,h.prior home_prior,a.prior away_prior,
           bonus*(1-neutral) home_bonus,draw,
           pow(10,(h.before-a.before+bonus*(1-neutral))/400.0) strength
    FROM {{ ref('int_matches') }} m
    JOIN experience h ON h.line=m.line AND h.team=m.home
    JOIN experience a ON a.line=m.line AND a.team=m.away
    CROSS JOIN settings
), probabilities AS (
    SELECT *,1+strength+draw*sqrt(strength) AS denominator FROM gaps
), outcomes AS (
    SELECT line,date,tournament,home,hg,ag,away,city,country,neutral,
           home_elo,away_elo,home_bonus,home_prior,away_prior,
           strength/denominator p_home,draw*sqrt(strength)/denominator p_draw,
           1/denominator p_away FROM probabilities
)
SELECT *, CASE WHEN hg>ag THEN p_home WHEN hg<ag THEN p_away ELSE p_draw END observed_p,
       CASE WHEN hg=ag THEN 'Draw'
            WHEN (hg>ag AND p_home<p_away) OR (ag>hg AND p_away<p_home) THEN 'Upset'
            ELSE 'Other win' END kind,
       CASE WHEN hg>ag THEN home WHEN hg<ag THEN away END winner
FROM outcomes

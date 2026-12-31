WITH records AS (
    SELECT 'results' source,line,date,home_team,away_team,home_score,away_score FROM {{ source('landing','raw_results') }}
    UNION ALL SELECT 'shootouts',line,date,home_team,away_team,NULL,NULL FROM {{ source('landing','raw_shootouts') }}
    UNION ALL SELECT 'goalscorers',line,date,home_team,away_team,NULL,NULL FROM {{ source('landing','raw_goalscorers') }}
    UNION ALL SELECT 'former_names',line,start_date,current,former,NULL,NULL FROM {{ source('landing','raw_former_names') }}
)
SELECT i.source,i.line,i.reason,r.date,r.home_team,r.away_team,
       coalesce(r.home_score,cast(m.hg as string)) hg,coalesce(r.away_score,cast(m.ag as string)) ag,
       CASE i.source WHEN 'results' THEN 'Excluded' ELSE 'Auxiliary only' END action
FROM {{ ref('int_issues') }} i JOIN records r USING(source,line)
LEFT JOIN {{ ref('int_matches') }} m ON cast(m.date as string)=r.date and m.home=r.home_team and m.away=r.away_team

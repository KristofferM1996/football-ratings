SELECT 'goalscorers' source, 'scorer' field,count(*) records,count(*)-count(scorer) missing FROM {{ source('landing','raw_goalscorers') }}
UNION ALL SELECT 'goalscorers','minute',count(*),count(*)-count(minute) FROM {{ source('landing','raw_goalscorers') }}
UNION ALL SELECT 'goalscorers','assist',count(*),count(*)-count(assist) FROM {{ source('landing','raw_goalscorers') }}
UNION ALL SELECT 'shootouts','first_shooter',count(*),count(*)-count(first_shooter) FROM {{ source('landing','raw_shootouts') }}

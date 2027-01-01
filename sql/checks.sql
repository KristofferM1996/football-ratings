CREATE TABLE reviewed AS
SELECT *, CASE
 WHEN date IS NULL OR date(date,'+0 days') IS NOT date THEN 'Invalid date'
 WHEN home_team IS NULL OR away_team IS NULL OR tournament IS NULL
   OR city IS NULL OR country IS NULL THEN 'Missing field'
 WHEN home_team=away_team THEN 'Same team'
 WHEN neutral IS NULL OR neutral NOT IN ('TRUE','FALSE') THEN 'Invalid venue'
 WHEN home_score IS NULL OR away_score IS NULL OR home_score='' OR away_score=''
   OR home_score GLOB '*[^0-9]*' OR away_score GLOB '*[^0-9]*' THEN 'Invalid score'
 WHEN count(*) OVER (PARTITION BY date,home_team,away_team)>1 THEN 'Repeated match key'
 END AS reason
FROM results;

CREATE TABLE issues AS
SELECT 'results' AS source, line, reason FROM reviewed WHERE reason IS NOT NULL;
CREATE TABLE teams AS
SELECT home_team AS team FROM reviewed WHERE reason IS NULL
UNION SELECT away_team FROM reviewed WHERE reason IS NULL;
CREATE TABLE tournaments AS SELECT DISTINCT tournament FROM reviewed WHERE reason IS NULL;
CREATE TABLE matches(
 line INTEGER PRIMARY KEY, date TEXT NOT NULL,
 home TEXT NOT NULL REFERENCES teams(team), away TEXT NOT NULL REFERENCES teams(team),
 hg INTEGER NOT NULL CHECK(hg>=0), ag INTEGER NOT NULL CHECK(ag>=0),
 neutral INTEGER NOT NULL, tournament TEXT NOT NULL REFERENCES tournaments(tournament),
 city TEXT NOT NULL, country TEXT NOT NULL, UNIQUE(date,home,away)
);
CREATE UNIQUE INDEX team_key ON teams(team);
CREATE UNIQUE INDEX tournament_key ON tournaments(tournament);
INSERT INTO matches
SELECT line,date,home_team,away_team,home_score,away_score,neutral='TRUE',tournament,city,country
FROM reviewed WHERE reason IS NULL;

INSERT INTO issues
SELECT 'former_names',line,'Invalid name or interval' FROM former_names
WHERE current IS NULL OR former IS NULL OR start_date IS NULL OR end_date IS NULL
 OR date(start_date,'+0 days') IS NOT start_date OR date(end_date,'+0 days') IS NOT end_date
 OR start_date>end_date OR current NOT IN (SELECT team FROM teams);
INSERT INTO issues
SELECT 'shootouts',s.line,CASE WHEN m.line IS NULL THEN 'No matching fixture' WHEN hg<>ag THEN 'Shootout with non-draw' ELSE 'Invalid shootout team' END FROM shootouts s
LEFT JOIN matches m ON (s.date,s.home_team,s.away_team)=(m.date,m.home,m.away)
WHERE m.line IS NULL OR m.hg<>m.ag OR winner IS NULL OR winner NOT IN (home,away)
 OR first_shooter NOT IN (home,away);
INSERT INTO issues
SELECT 'goalscorers',g.line,'Missing match or invalid goal field' FROM goalscorers g
LEFT JOIN matches m ON (g.date,g.home_team,g.away_team)=(m.date,m.home,m.away)
WHERE m.line IS NULL OR team IS NULL OR team NOT IN (home,away)
 OR minute='' OR minute GLOB '*[^0-9]*' OR own_goal IS NULL OR penalty IS NULL
 OR own_goal NOT IN ('TRUE','FALSE') OR penalty NOT IN ('TRUE','FALSE');

CREATE VIEW multiple_games AS
SELECT date,team,count(*) games FROM (
 SELECT date,home team FROM matches UNION ALL SELECT date,away FROM matches
) GROUP BY date,team HAVING count(*)>1;

-- The same teams, score and city on two days in a row. They may be one game entered
-- twice, or two real games. Kept in the ratings, and listed for a manual check.
CREATE VIEW possible_repeats AS
SELECT a.line,b.line AS later_line,a.date,b.date AS later_date,a.home,a.hg,a.ag,a.away,
 a.tournament,a.city
FROM matches a JOIN matches b USING(home,away,hg,ag,city)
WHERE b.date=date(a.date,'+1 day');

CREATE TABLE history(line INTEGER REFERENCES matches, team TEXT REFERENCES teams(team),
 before REAL, change REAL, day_end REAL, PRIMARY KEY(line,team));
CREATE INDEX history_team ON history(team,line);
CREATE VIEW ratings AS
SELECT DISTINCT team,date,day_end AS elo FROM history JOIN matches USING(line)
JOIN (SELECT team,max(date) date FROM history JOIN matches USING(line) GROUP BY team) USING(team,date);
CREATE TABLE forecasts(line INTEGER REFERENCES matches, model TEXT, actual INTEGER,
 p_home REAL, p_draw REAL, p_away REAL, PRIMARY KEY(line,model));
CREATE VIEW scores AS
SELECT *, -ln(CASE actual WHEN 0 THEN p_home WHEN 1 THEN p_draw ELSE p_away END) loss,
 actual=CASE max(p_home,p_draw,p_away) WHEN p_home THEN 0 WHEN p_draw THEN 1 ELSE 2 END hit
FROM forecasts;

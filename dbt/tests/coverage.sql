{{ config(tags=['publish']) }}
select 'row counts' problem
where (select count(*) from {{ ref('strength') }})<>100182
   or (select count(*) from {{ ref('matches') }})<>50091
   or (select count(*) from {{ ref('upsets') }})<>9678
   or (select count(*) from {{ ref('predictions') }})<>20151
union all
select 'holdout' from {{ ref('predictions') }}
group by line
having count(distinct model)<>3 or min(year(date))<2020
   or count_if(actual=case when hg>ag then 0 when hg=ag then 1 else 2 end)<>3

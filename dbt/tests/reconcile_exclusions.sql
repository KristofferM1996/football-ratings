{{ config(tags=['clean']) }}
select 'Unexpected accepted rows or exclusions' as error
where (select count(*) from {{ ref('int_matches') }}) <> 50091
   or (select count(*) from {{ ref('int_issues') }} where source = 'results') <> 2
   or (select count(distinct line) from {{ ref('int_issues') }}
       where source='results' and line in (9650,9651) and reason='Repeated match key') <> 2
   or (select count(*) from {{ ref('int_issues') }} where source='shootouts') <> 38
   or (select count(*) from {{ ref('int_issues') }}) <> 40

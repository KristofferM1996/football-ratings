{{ config(tags=['publish']) }}
select line from {{ ref('strength') }}
group by line
having count(*)<>2 or count(distinct team)<>2 or count(change)<>2 or abs(sum(change))>1e-9

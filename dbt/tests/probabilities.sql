{{ config(tags=['publish']) }}
with distributions as (
    select line, model,
        {% if var('fault_copy', false) %}
        case when model='Elo' and line=min(line) over () then p_home+0.1 else p_home end as p_home,
        {% else %}
        p_home,
        {% endif %}
        p_draw,p_away from {{ ref('predictions') }}
    union all
    select line, 'Archive', p_home,p_draw,p_away from {{ ref('matches') }}
)
select * from distributions
where p_home is null or p_draw is null or p_away is null
   or least(p_home,p_draw,p_away)<0 or greatest(p_home,p_draw,p_away)>1
   or abs(p_home+p_draw+p_away-1)>1e-12

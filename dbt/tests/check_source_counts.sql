{{ config(tags=['clean']) }}
{% for name, expected in [('results',50093),('goalscorers',47914),('shootouts',734),('former_names',36)] %}
select '{{ name }}' as dataset
where (select count(*) from {{ source('landing', 'raw_' ~ name) }}) <> {{ expected }}
   or (select count(*) from {{ ref('stg_' ~ name) }}) <> {{ expected }}
   or (select count(distinct line) from {{ ref('stg_' ~ name) }}) <> {{ expected }}
{% if not loop.last %}union all{% endif %}
{% endfor %}

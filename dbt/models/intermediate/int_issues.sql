{{ config(materialized='table') }}
{% for dataset in ['results', 'former_names', 'shootouts', 'goalscorers'] %}
select '{{ dataset }}' as source, line, reason
from {{ ref('stg_' ~ dataset) }}
where reason is not null
{% if not loop.last %}union all{% endif %}
{% endfor %}

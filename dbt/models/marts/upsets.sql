select row_number() over (order by observed_p,date,line) as rank, *
from {{ ref('matches') }} where kind='Upset'

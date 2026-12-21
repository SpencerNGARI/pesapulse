select *
from {{ ref('fct_transactions') }}
where net_revenue_kes < 0

select *
from {{ ref('fct_credit_loans') }}
where default_flag = 1
  and repaid_date is not null

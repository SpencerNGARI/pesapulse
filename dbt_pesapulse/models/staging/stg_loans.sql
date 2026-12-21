{{ config(materialized='view') }}

select
    cast(l.loan_id as varchar) as loan_id,
    cast(l.customer_id as varchar) as customer_id,
    cast(l.disbursed_date as date) as disbursed_date,
    cast(l.principal_kes as double) as principal_kes,
    cast(l.interest_fee_kes as double) as interest_fee_kes,
    cast(l.due_date as date) as due_date,
    cast(l.repaid_date as date) as repaid_date,
    cast(l.default_flag as integer) as default_flag
from {{ source('raw_fintech', 'raw_loans') }} l
inner join {{ ref('stg_customers') }} c
    on c.customer_id = l.customer_id
where l.principal_kes > 0
  and l.due_date >= l.disbursed_date

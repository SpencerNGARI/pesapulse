{{ config(materialized='table') }}

select
    loan_id,
    customer_id,
    disbursed_date,
    principal_kes,
    interest_fee_kes,
    due_date,
    repaid_date,
    default_flag
from {{ ref('stg_loans') }}

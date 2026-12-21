{{ config(materialized='table') }}

select
    txn_id,
    customer_id,
    timestamp,
    txn_type,
    amount_kes,
    gross_fee_kes,
    net_revenue_kes,
    status
from {{ ref('stg_transactions') }}

{{ config(materialized='table') }}

select
    c.customer_id,
    c.signup_date,
    c.account_tier,
    c.kyc_status,
    c.county_region,
    c.acquisition_channel,
    v.total_txns,
    v.txns_last_30d,
    v.txns_prev_30d,
    v.gtv_last_30d_kes,
    v.net_rev_total_kes,
    v.days_since_last_txn,
    v.failed_txn_count,
    v.open_support_tickets,
    v.has_defaulted_loan
from {{ ref('dim_customers') }} c
left join {{ ref('int_customer_velocity_30d') }} v
    on v.customer_id = c.customer_id

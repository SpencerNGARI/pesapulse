{{ config(materialized='view') }}

with activity as (
    select
        t.customer_id,
        date_trunc('month', t.timestamp) as activity_month,
        count(*) as txn_count,
        sum(t.amount_kes) as gtv_kes,
        sum(t.net_revenue_kes) as net_revenue_kes
    from {{ ref('stg_transactions') }} t
    where t.status = 'Success'
    group by 1, 2
)
select
    a.customer_id,
    date_trunc('month', c.signup_date) as cohort_month,
    a.activity_month,
    date_diff('month', date_trunc('month', c.signup_date), a.activity_month) as months_since_signup,
    a.txn_count,
    a.gtv_kes,
    a.net_revenue_kes
from activity a
inner join {{ ref('stg_customers') }} c
    on c.customer_id = a.customer_id

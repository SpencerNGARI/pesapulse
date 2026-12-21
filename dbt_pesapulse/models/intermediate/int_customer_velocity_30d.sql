{{ config(materialized='view') }}

with anchor as (
    select max(timestamp) as warehouse_max_timestamp
    from {{ ref('stg_transactions') }}
),
transaction_summary as (
    select
        t.customer_id,
        count(*) as total_txns,
        count(*) filter (
            where t.timestamp >= (select warehouse_max_timestamp from anchor) - interval 30 day
        ) as txns_last_30d,
        count(*) filter (
            where t.timestamp >= (select warehouse_max_timestamp from anchor) - interval 60 day
              and t.timestamp < (select warehouse_max_timestamp from anchor) - interval 30 day
        ) as txns_prev_30d,
        coalesce(sum(t.amount_kes) filter (
            where t.timestamp >= (select warehouse_max_timestamp from anchor) - interval 30 day
        ), 0) as gtv_last_30d_kes,
        coalesce(sum(t.net_revenue_kes), 0) as net_rev_total_kes,
        date_diff(
            'day',
            max(t.timestamp),
            (select warehouse_max_timestamp from anchor)
        ) as days_since_last_txn,
        count(*) filter (where t.status = 'Failed') as failed_txn_count
    from {{ ref('stg_transactions') }} t
    group by 1
),
support_summary as (
    select customer_id, count(*) as open_support_tickets
    from {{ ref('stg_support_events') }}
    group by 1
),
loan_summary as (
    select
        customer_id,
        max(default_flag) as has_defaulted_loan
    from {{ ref('stg_loans') }}
    group by 1
)
select
    c.customer_id,
    coalesce(v.total_txns, 0) as total_txns,
    coalesce(v.txns_last_30d, 0) as txns_last_30d,
    coalesce(v.txns_prev_30d, 0) as txns_prev_30d,
    coalesce(v.gtv_last_30d_kes, 0) as gtv_last_30d_kes,
    coalesce(v.net_rev_total_kes, 0) as net_rev_total_kes,
    coalesce(v.days_since_last_txn, 0) as days_since_last_txn,
    coalesce(v.failed_txn_count, 0) as failed_txn_count,
    coalesce(s.open_support_tickets, 0) as open_support_tickets,
    coalesce(l.has_defaulted_loan, 0) as has_defaulted_loan
from {{ ref('stg_customers') }} c
left join transaction_summary v on v.customer_id = c.customer_id
left join support_summary s on s.customer_id = c.customer_id
left join loan_summary l on l.customer_id = c.customer_id

{{ config(materialized='view') }}

with source as (
    select *
    from {{ source('raw_fintech', 'raw_transactions') }}
),
deduplicated as (
    select *,
        row_number() over (
            partition by txn_id
            order by timestamp
        ) as rn
    from source
    where gross_fee_kes >= 0
)
select
    cast(t.txn_id as varchar) as txn_id,
    cast(t.customer_id as varchar) as customer_id,
    cast(t.timestamp as timestamp) as timestamp,
    cast(t.txn_type as varchar) as txn_type,
    cast(t.amount_kes as double) as amount_kes,
    cast(t.gross_fee_kes as double) as gross_fee_kes,
    {{ calc_net_revenue('t.gross_fee_kes') }} as net_revenue_kes,
    cast(t.status as varchar) as status
from deduplicated t
inner join {{ ref('stg_customers') }} c
    on c.customer_id = t.customer_id
where t.rn = 1

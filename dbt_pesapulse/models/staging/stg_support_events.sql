{{ config(materialized='view') }}

select
    cast(s.ticket_id as varchar) as ticket_id,
    cast(s.customer_id as varchar) as customer_id,
    cast(s.created_at as timestamp) as created_at,
    cast(s.issue_category as varchar) as issue_category,
    cast(s.resolution_time_hrs as double) as resolution_time_hrs
from {{ source('raw_fintech', 'raw_support_events') }} s
inner join {{ ref('stg_customers') }} c
    on c.customer_id = s.customer_id
where s.resolution_time_hrs >= 0

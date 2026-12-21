{{ config(materialized='table') }}

select
    ticket_id,
    customer_id,
    created_at,
    issue_category,
    resolution_time_hrs
from {{ ref('stg_support_events') }}

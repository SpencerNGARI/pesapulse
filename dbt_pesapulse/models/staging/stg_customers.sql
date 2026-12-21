{{ config(materialized='view') }}

with source as (
    select *
    from {{ source('raw_fintech', 'raw_customers') }}
),
deduplicated as (
    select *,
        row_number() over (
            partition by customer_id
            order by signup_date
        ) as rn
    from source
)
select
    cast(customer_id as varchar) as customer_id,
    cast(signup_date as date) as signup_date,
    cast(account_tier as varchar) as account_tier,
    cast(kyc_status as varchar) as kyc_status,
    cast(county_region as varchar) as county_region,
    cast(acquisition_channel as varchar) as acquisition_channel
from deduplicated
where rn = 1

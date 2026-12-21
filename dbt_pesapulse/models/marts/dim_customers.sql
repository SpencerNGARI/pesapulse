{{ config(materialized='table') }}

select
    customer_id,
    signup_date,
    account_tier,
    kyc_status,
    county_region,
    acquisition_channel
from {{ ref('stg_customers') }}

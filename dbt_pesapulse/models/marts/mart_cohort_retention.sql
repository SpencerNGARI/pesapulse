{{ config(materialized='table') }}

with activity as (
    select
        a.cohort_month,
        a.months_since_signup,
        c.account_tier,
        c.acquisition_channel,
        c.county_region,
        a.customer_id,
        a.gtv_kes,
        a.net_revenue_kes
    from {{ ref('int_cohort_monthly_activity') }} a
    inner join {{ ref('dim_customers') }} c
        on c.customer_id = a.customer_id
),
cohort_sizes as (
    select
        date_trunc('month', signup_date) as cohort_month,
        account_tier,
        acquisition_channel,
        county_region,
        count(distinct customer_id) as cohort_size
    from {{ ref('dim_customers') }}
    group by 1, 2, 3, 4
)
select
    a.cohort_month,
    a.months_since_signup,
    a.account_tier,
    a.acquisition_channel,
    a.county_region,
    s.cohort_size,
    count(distinct a.customer_id) as active_users,
    round(count(distinct a.customer_id) * 1.0 / nullif(s.cohort_size, 0), 4) as retention_rate,
    sum(a.gtv_kes) as cohort_gtv_kes,
    sum(a.net_revenue_kes) as cohort_net_revenue_kes
from activity a
inner join cohort_sizes s
    on s.cohort_month = a.cohort_month
   and s.account_tier = a.account_tier
   and s.acquisition_channel = a.acquisition_channel
   and s.county_region = a.county_region
where a.months_since_signup between 0 and 12
group by 1, 2, 3, 4, 5, 6

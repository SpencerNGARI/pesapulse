{% test no_orphan_customer(model, column_name) %}
select r.*
from {{ model }} r
left join {{ ref('stg_customers') }} c
  on c.customer_id = cast(r.{{ column_name }} as varchar)
where c.customer_id is null
{% endtest %}

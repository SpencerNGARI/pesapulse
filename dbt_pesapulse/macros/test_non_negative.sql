{% test non_negative(model, column_name) %}
select *
from {{ model }}
where cast({{ column_name }} as double) < 0
{% endtest %}

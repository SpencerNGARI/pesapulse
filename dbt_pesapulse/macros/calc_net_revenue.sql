{% macro calc_net_revenue(gross_fee_col) -%}
ROUND(CAST({{ gross_fee_col }} AS DOUBLE) / 1.15, 2)
{%- endmacro %}

{# Nilai di luar rentang wajar = kemungkinan salah ketik di sumber (mis. kelebihan/kekurangan nol). NULL diabaikan. #}
{% test dalam_rentang(model, column_name, min_value, max_value) %}
select *
from {{ model }}
where {{ column_name }} is not null
  and ({{ column_name }} < {{ min_value }} or {{ column_name }} > {{ max_value }})
{% endtest %}

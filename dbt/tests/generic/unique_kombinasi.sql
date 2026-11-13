{# Grain test: kombinasi kolom harus unik (pengganti dbt_utils.unique_combination_of_columns). #}
{% test unique_kombinasi(model, kolom) %}
select {{ kolom | join(', ') }}, count(*) as n
from {{ model }}
group by {{ kolom | join(', ') }}
having count(*) > 1
{% endtest %}

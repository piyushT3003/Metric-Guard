{{ config(materialized='table') }}

-- Finance: gross revenue as certified in the metric dictionary.
select sum(gross_amount) as gross_revenue
from {{ ref('orders') }}
where is_test = 0

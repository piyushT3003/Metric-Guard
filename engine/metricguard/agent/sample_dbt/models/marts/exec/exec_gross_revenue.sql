{{ config(materialized='view') }}

-- Executive dashboard tile "Gross revenue".
select sum(gross_amount - discount_amount) as gross_revenue
from {{ ref('orders') }}
where is_test = 0

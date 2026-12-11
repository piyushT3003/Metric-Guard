select
    sum(gross_amount - discount_amount) / nullif(count(distinct order_id), 0) as aov
from {{ ref('orders') }}
where is_test = 0

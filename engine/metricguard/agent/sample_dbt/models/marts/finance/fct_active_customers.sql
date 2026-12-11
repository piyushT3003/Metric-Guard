select count(distinct customer_id) as active_customers
from {{ ref('orders') }}
where is_test = 0

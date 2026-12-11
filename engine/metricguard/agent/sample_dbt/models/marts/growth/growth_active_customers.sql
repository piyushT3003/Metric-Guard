-- Growth team: customers who purchased.
select count(customer_id) as active_customers
from {{ ref('orders') }}
where is_test = 0

-- Marketing weekly report: total revenue.
select sum(gross_amount) as total_revenue
from {{ ref('orders') }}

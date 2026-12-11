-- Operations: revenue next to fulfilled line items.
select sum(orders.gross_amount) as gross_revenue
from {{ ref('orders') }} as orders
join {{ ref('line_items') }} as line_items
  on orders.order_id = line_items.order_id
where orders.is_test = 0

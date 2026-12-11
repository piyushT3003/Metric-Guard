select
    order_id,
    customer_id,
    gross_amount,
    discount_amount,
    refund_amount,
    is_test
from {{ source('shop', 'orders') }}

USE bookstore_db;

SELECT COUNT(*) AS mismatched_orders
FROM orders o
LEFT JOIN (
    SELECT order_id,
           SUM(quantity * unit_price) AS amount
    FROM order_details
    GROUP BY order_id
) d ON o.order_id = d.order_id
WHERE o.total_amount <> COALESCE(d.amount,0);

SELECT COUNT(*) AS orphan_details
FROM order_details d
LEFT JOIN orders o ON d.order_id = o.order_id
LEFT JOIN books b ON d.book_id = b.book_id
WHERE o.order_id IS NULL OR b.book_id IS NULL;
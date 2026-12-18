USE bookstore_db;

DROP TEMPORARY TABLE IF EXISTS digits;
DROP TEMPORARY TABLE IF EXISTS seq;

CREATE TEMPORARY TABLE seq (
    n INT PRIMARY KEY
);

INSERT INTO seq (n)
WITH digits AS (
    SELECT 0 AS d
    UNION ALL SELECT 1
    UNION ALL SELECT 2
    UNION ALL SELECT 3
    UNION ALL SELECT 4
    UNION ALL SELECT 5
    UNION ALL SELECT 6
    UNION ALL SELECT 7
    UNION ALL SELECT 8
    UNION ALL SELECT 9
)
SELECT 1+a.d+10*b.d+100*c.d+1000*d.d+10000*e.d
FROM digits a
CROSS JOIN digits b
CROSS JOIN digits c
CROSS JOIN digits d
CROSS JOIN digits e
WHERE a.d+10*b.d+100*c.d+1000*d.d+10000*e.d < 40000;

START TRANSACTION;

INSERT IGNORE INTO categories VALUES
(1,'Textbooks'),
(2,'Novels'),
(3,'Self-help'),
(4,'Technology'),
(5,'Business');

INSERT INTO books
SELECT n, 1+MOD(n-1,5),
       CONCAT('Book ',n),
       50000+MOD(n*7919,250000),
       20+MOD(n,180)
FROM seq
WHERE n <= 5000;

INSERT INTO customers
SELECT n, CONCAT('Customer ',n),
       CONCAT('customer',n,'@example.test'),
       CONCAT('09',LPAD(n,8,'0'))
FROM seq
WHERE n <= 10000;

INSERT INTO orders
SELECT n, 1+MOD(n-1,10000),
       DATE_ADD('2026-01-01 08:00:00',
       INTERVAL MOD(n,350) DAY),
       0
FROM seq
WHERE n <= 20000;

INSERT INTO order_details
SELECT s.n,
       1+FLOOR((s.n-1)/2),
       b.book_id,
       1+MOD(s.n,3),
       b.price
FROM seq s
JOIN books b
ON b.book_id = 1+MOD(s.n-1,5000);

UPDATE orders o
JOIN (
    SELECT order_id,
           SUM(quantity * unit_price) AS amount
    FROM order_details
    GROUP BY order_id
) d ON o.order_id = d.order_id
SET o.total_amount = d.amount;

COMMIT;

DROP TEMPORARY TABLE seq;
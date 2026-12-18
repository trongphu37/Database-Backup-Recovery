-- After restore, replace bookstore_test_REPLACE with the displayed test schema. Expect zeros.
SELECT 'categories' AS table_name,
    (SELECT COUNT(*) FROM bookstore_db.categories a LEFT JOIN bookstore_test_REPLACE.categories b USING (category_id)
     WHERE b.category_id IS NULL OR NOT (BINARY a.category_name <=> BINARY b.category_name)) AS missing_or_changed,
    (SELECT COUNT(*) FROM bookstore_test_REPLACE.categories b LEFT JOIN bookstore_db.categories a USING (category_id)
     WHERE a.category_id IS NULL) AS extra_rows
UNION ALL
SELECT 'books' AS table_name,
    (SELECT COUNT(*) FROM bookstore_db.books a LEFT JOIN bookstore_test_REPLACE.books b USING (book_id)
     WHERE b.book_id IS NULL OR NOT (BINARY a.category_id <=> BINARY b.category_id AND BINARY a.title <=> BINARY b.title AND BINARY a.price <=> BINARY b.price AND BINARY a.stock <=> BINARY b.stock)) AS missing_or_changed,
    (SELECT COUNT(*) FROM bookstore_test_REPLACE.books b LEFT JOIN bookstore_db.books a USING (book_id)
     WHERE a.book_id IS NULL) AS extra_rows
UNION ALL
SELECT 'customers' AS table_name,
    (SELECT COUNT(*) FROM bookstore_db.customers a LEFT JOIN bookstore_test_REPLACE.customers b USING (customer_id)
     WHERE b.customer_id IS NULL OR NOT (BINARY a.full_name <=> BINARY b.full_name AND BINARY a.email <=> BINARY b.email AND BINARY a.phone <=> BINARY b.phone)) AS missing_or_changed,
    (SELECT COUNT(*) FROM bookstore_test_REPLACE.customers b LEFT JOIN bookstore_db.customers a USING (customer_id)
     WHERE a.customer_id IS NULL) AS extra_rows
UNION ALL
SELECT 'orders' AS table_name,
    (SELECT COUNT(*) FROM bookstore_db.orders a LEFT JOIN bookstore_test_REPLACE.orders b USING (order_id)
     WHERE b.order_id IS NULL OR NOT (BINARY a.customer_id <=> BINARY b.customer_id AND BINARY a.order_date <=> BINARY b.order_date AND BINARY a.total_amount <=> BINARY b.total_amount)) AS missing_or_changed,
    (SELECT COUNT(*) FROM bookstore_test_REPLACE.orders b LEFT JOIN bookstore_db.orders a USING (order_id)
     WHERE a.order_id IS NULL) AS extra_rows
UNION ALL
SELECT 'order_details' AS table_name,
    (SELECT COUNT(*) FROM bookstore_db.order_details a LEFT JOIN bookstore_test_REPLACE.order_details b USING (detail_id)
     WHERE b.detail_id IS NULL OR NOT (BINARY a.order_id <=> BINARY b.order_id AND BINARY a.book_id <=> BINARY b.book_id AND BINARY a.quantity <=> BINARY b.quantity AND BINARY a.unit_price <=> BINARY b.unit_price)) AS missing_or_changed,
    (SELECT COUNT(*) FROM bookstore_test_REPLACE.order_details b LEFT JOIN bookstore_db.order_details a USING (detail_id)
     WHERE a.detail_id IS NULL) AS extra_rows;

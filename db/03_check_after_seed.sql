-- Не меняет данные. Запускать в базе chudo_obuv после 01_schema и 02_seed.
SELECT (SELECT count(*) FROM roles) AS roles_count,
       (SELECT count(*) FROM users) AS users_count,
       (SELECT count(*) FROM products) AS products_count,
       (SELECT count(*) FROM sizes) AS sizes_count,
       (SELECT count(*) FROM stock_items) AS stock_items_count,
       (SELECT count(*) FROM orders) AS orders_count,
       (SELECT count(*) FROM order_items) AS order_items_count;

-- Пример агрегирования остатков и определения скидки по прошлому месяцу:
SELECT p.sku, p.name, p.price,
       COALESCE(SUM(si.quantity),0) AS total_stock,
       EXISTS (
           SELECT 1 FROM order_items oi JOIN orders o ON o.id=oi.order_id
           WHERE oi.product_id=p.id
             AND o.order_date >= (date_trunc('month',CURRENT_DATE) - INTERVAL '1 month')::date
             AND o.order_date < date_trunc('month',CURRENT_DATE)::date
       ) AS had_orders_previous_month
FROM products p LEFT JOIN stock_items si ON si.product_id=p.id
GROUP BY p.id
ORDER BY p.sku;

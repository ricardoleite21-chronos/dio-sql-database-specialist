-- Independent examples: run after loading the seed.
-- Q01: projection, filter and sorting
SELECT sku,name,price FROM products WHERE price>=50 ORDER BY price DESC,sku;
-- Q02: INNER JOIN
SELECT p.sku,p.name,s.name AS supplier FROM products p
JOIN suppliers s ON s.supplier_id=p.supplier_id ORDER BY p.sku;
-- Q03: LEFT JOIN, including customers without orders
SELECT c.customer_code,COUNT(o.order_id) AS orders
FROM customers c LEFT JOIN sales_orders o ON o.customer_id=c.customer_id
GROUP BY c.customer_code ORDER BY orders DESC,c.customer_code;
-- Q04: HAVING and aggregate
SELECT customer_id,SUM(order_total) AS amount FROM v_order_finance
WHERE status='CONFIRMED' GROUP BY customer_id HAVING SUM(order_total)>100
ORDER BY amount DESC,customer_id;
-- Q05: subquery
SELECT sku,price FROM products WHERE price>(SELECT AVG(price) FROM products) ORDER BY sku;
-- Q06: CTE (MySQL 8+)
WITH totals AS (SELECT customer_id,SUM(order_total) AS total FROM v_order_finance
WHERE status='CONFIRMED' GROUP BY customer_id)
SELECT customer_id,total FROM totals ORDER BY total DESC,customer_id;
-- Q07: window function
SELECT order_id,customer_id,order_total,
DENSE_RANK() OVER (ORDER BY order_total DESC) AS revenue_rank
FROM v_order_finance WHERE status='CONFIRMED' ORDER BY revenue_rank,order_id;
-- Q08: CASE
SELECT sku,CASE WHEN quantity<5 THEN 'REORDER' ELSE 'OK' END AS stock_state
FROM inventory JOIN products USING(product_id) ORDER BY sku;
-- Q09: finance view, pending payments excluded, refunds deducted
SELECT order_id,order_total,net_paid,order_total-net_paid AS open_balance
FROM v_order_finance WHERE status='CONFIRMED' ORDER BY order_id;
-- Q10: operational failures
SELECT event_type,event_count FROM v_ops_summary ORDER BY event_type;
-- Q11: service orders
SELECT work_order_id,status,service_total FROM v_work_order_cost ORDER BY work_order_id;
-- Q12: anti-join
SELECT o.order_id FROM sales_orders o
WHERE NOT EXISTS (SELECT 1 FROM payments p WHERE p.order_id=o.order_id AND p.status='PAID')
ORDER BY o.order_id;

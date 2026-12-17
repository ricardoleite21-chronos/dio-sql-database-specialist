-- Views preaggregate each child table, avoiding multiplication of items x payments.
CREATE VIEW v_order_finance AS
SELECT o.order_id, o.customer_id, o.status, o.created_at,
       COALESCE(i.order_total,0.00) AS order_total,
       COALESCE(p.paid_total,0.00) AS paid_total,
       COALESCE(p.refunded_total,0.00) AS refunded_total,
       COALESCE(p.paid_total,0.00) - COALESCE(p.refunded_total,0.00) AS net_paid
FROM sales_orders o
LEFT JOIN (
    SELECT order_id, SUM(quantity * unit_price) AS order_total
    FROM order_items GROUP BY order_id
) i ON i.order_id=o.order_id
LEFT JOIN (
    SELECT order_id,
           SUM(CASE WHEN status='PAID' THEN amount ELSE 0 END) AS paid_total,
           SUM(CASE WHEN status='REFUNDED' THEN amount ELSE 0 END) AS refunded_total
    FROM payments GROUP BY order_id
) p ON p.order_id=o.order_id;

-- Only aggregate operational data is exposed to the reporting role.
CREATE SQL SECURITY DEFINER VIEW v_ops_summary AS
SELECT event_type, COUNT(*) AS event_count
FROM ops_events GROUP BY event_type;

CREATE VIEW v_work_order_cost AS
SELECT w.work_order_id, w.status, w.opened_at, w.completed_at,
       COALESCE(SUM(l.quantity*l.unit_price),0.00) AS service_total
FROM work_orders w LEFT JOIN work_order_lines l ON l.work_order_id=w.work_order_id
GROUP BY w.work_order_id,w.status,w.opened_at,w.completed_at;

DELIMITER $$
CREATE TRIGGER tr_inventory_audit AFTER UPDATE ON inventory
FOR EACH ROW
BEGIN
    IF OLD.quantity <> NEW.quantity THEN
        INSERT INTO stock_audit(product_id,old_quantity,new_quantity)
        VALUES (NEW.product_id,OLD.quantity,NEW.quantity);
    END IF;
END$$

-- Owns the transaction. Invoke from a fresh/autocommit connection, not inside
-- a caller-managed transaction (MySQL START TRANSACTION implicitly commits).
-- Unique request key serializes retries; row lock on stock prevents overselling.
CREATE PROCEDURE sp_place_order(
    IN p_customer_id INT UNSIGNED,
    IN p_sku VARCHAR(30),
    IN p_quantity INT,
    IN p_request_key VARCHAR(64),
    OUT p_order_id BIGINT UNSIGNED
)
SQL SECURITY DEFINER
BEGIN
    DECLARE v_product INT UNSIGNED DEFAULT NULL;
    DECLARE v_available INT DEFAULT NULL;
    DECLARE v_price DECIMAL(12,2);
    DECLARE v_order_customer INT UNSIGNED;
    DECLARE v_status VARCHAR(16);
    DECLARE v_old_product INT UNSIGNED;
    DECLARE v_old_qty INT;
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;

    SET p_order_id=NULL;
    IF p_quantity IS NULL OR p_quantity < 1 OR p_quantity > 1000
       OR p_request_key IS NULL OR CHAR_LENGTH(TRIM(p_request_key))=0
       OR p_sku IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='invalid order request';
    END IF;

    START TRANSACTION;
    SELECT product_id, price INTO v_product, v_price
    FROM products WHERE sku=p_sku;
    IF v_product IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='unknown product';
    END IF;
    INSERT INTO sales_orders(customer_id,request_key,status)
    VALUES(p_customer_id,p_request_key,'DRAFT')
    ON DUPLICATE KEY UPDATE order_id=LAST_INSERT_ID(order_id);

    SELECT order_id,customer_id,status
    INTO p_order_id,v_order_customer,v_status
    FROM sales_orders WHERE request_key=p_request_key FOR UPDATE;
    IF v_order_customer <> p_customer_id THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='idempotency conflict';
    END IF;
    IF v_status='CONFIRMED' THEN
        SELECT product_id,quantity INTO v_old_product,v_old_qty
        FROM order_items WHERE order_id=p_order_id FOR UPDATE;
        IF v_old_product IS NULL OR v_old_product<>v_product OR v_old_qty<>p_quantity THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='idempotency conflict';
        END IF;
    ELSEIF v_status='DRAFT' THEN
        SELECT quantity INTO v_available FROM inventory
        WHERE product_id=v_product FOR UPDATE;
        IF v_available IS NULL OR v_available<p_quantity THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='insufficient stock';
        END IF;
        UPDATE inventory SET quantity=quantity-p_quantity WHERE product_id=v_product;
        INSERT INTO order_items(order_id,product_id,quantity,unit_price)
        VALUES(p_order_id,v_product,p_quantity,v_price);
        UPDATE sales_orders SET status='CONFIRMED' WHERE order_id=p_order_id;
    ELSE
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='order cannot be replayed';
    END IF;
    COMMIT;
END$$
DELIMITER ;

-- Dynamic SQL with a closed allowlist; no raw user-controlled identifier.
DELIMITER $$
CREATE PROCEDURE sp_count_entity(IN p_entity VARCHAR(32), OUT p_count BIGINT)
SQL SECURITY INVOKER
BEGIN
    SET @partsops_count = NULL;
    CASE p_entity
      WHEN 'customers' THEN SET @partsops_statement = 'SELECT COUNT(*) INTO @partsops_count FROM customers';
      WHEN 'products' THEN SET @partsops_statement = 'SELECT COUNT(*) INTO @partsops_count FROM products';
      ELSE SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='unsupported entity';
    END CASE;
    PREPARE partsops_stmt FROM @partsops_statement;
    EXECUTE partsops_stmt;
    DEALLOCATE PREPARE partsops_stmt;
    SET p_count = @partsops_count;
END$$
DELIMITER ;

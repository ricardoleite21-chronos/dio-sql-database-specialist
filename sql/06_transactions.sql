-- Manual examples; isolated lab only. Neither UPDATE survives this transaction.
START TRANSACTION;
UPDATE inventory SET quantity=quantity+1 WHERE product_id=5;
SAVEPOINT before_second_update;
UPDATE inventory SET quantity=quantity+2 WHERE product_id=5;
ROLLBACK TO SAVEPOINT before_second_update;
SELECT product_id,quantity FROM inventory WHERE product_id=5;
ROLLBACK;
-- For concurrent sessions use the validator: controlled lock contention and idempotency.
SELECT @@transaction_isolation AS session_isolation;

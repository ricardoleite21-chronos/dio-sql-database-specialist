-- Basic DML in a reversible transaction (run on the dedicated lab schema).
START TRANSACTION;
INSERT INTO suppliers(name) VALUES ('CRUD Demonstration');
SELECT supplier_id,name FROM suppliers WHERE name='CRUD Demonstration';
UPDATE suppliers SET name='CRUD Updated' WHERE name='CRUD Demonstration';
DELETE FROM suppliers WHERE name='CRUD Updated';
ROLLBACK;
-- Safe dynamic SQL.
CALL sp_count_entity('products', @parts_count);
SELECT @parts_count AS product_count;

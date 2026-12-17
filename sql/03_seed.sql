INSERT INTO customers(customer_code,customer_type,display_name,legal_name) VALUES
('PF-001','PF','Cliente Sintético A',NULL),
('PJ-001','PJ','Oficina Exemplo','Empresa Fictícia A'),
('PF-002','PF','Cliente Sintético B',NULL);
INSERT INTO suppliers(name) VALUES ('Fornecedor Alfa'),('Fornecedor Beta');
INSERT INTO products(sku,name,supplier_id,price) VALUES
('FILTER-A','Filtro de óleo',1,50.00),('BRAKE-B','Pastilha de freio',2,120.00),
('BELT-C','Correia',1,80.00),('CONCURRENT','Item teste concorrência',2,10.00),
('ROLLBACK','Item teste rollback',1,5.00);
INSERT INTO inventory(product_id,quantity) VALUES (1,50),(2,50),(3,50),(4,5),(5,10);
CALL sp_place_order(1,'FILTER-A',2,'seed-01',@o1);
CALL sp_place_order(2,'BRAKE-B',1,'seed-02',@o2);
CALL sp_place_order(3,'BELT-C',3,'seed-03',@o3);
CALL sp_place_order(1,'BELT-C',1,'seed-04',@o4);
INSERT INTO payments(order_id,method,status,amount) VALUES
(@o1,'PIX','PAID',70.00),(@o1,'CARD','PAID',30.00),
(@o2,'CARD','PAID',120.00),(@o3,'PIX','PAID',240.00),
(@o3,'PIX','REFUNDED',40.00),(@o4,'BOLETO','PENDING',80.00);
INSERT INTO shipments(order_id,tracking_code,status) VALUES
(@o1,'TRACK-SYN-001','DELIVERED'),(@o2,'TRACK-SYN-002','SHIPPED'),
(@o3,'TRACK-SYN-003','FAILED'),(@o4,'TRACK-SYN-004','PENDING');
INSERT INTO vehicles(customer_id,vehicle_code,model_label) VALUES
(1,'VEH-SYN-A','Modelo A'),(2,'VEH-SYN-B','Modelo B'),(3,'VEH-SYN-C','Modelo C');
INSERT INTO service_teams(name,specialty) VALUES ('Equipe A','Mecânica'),('Equipe B','Elétrica');
INSERT INTO service_catalog(title,standard_price) VALUES ('Revisão',150.00),('Diagnóstico',90.00),('Instalação',120.00);
INSERT INTO work_orders(vehicle_id,team_id,status,opened_at,completed_at) VALUES
(1,1,'DONE','2025-01-01','2025-01-02'),(2,1,'AUTHORIZED','2025-01-03',NULL),
(3,2,'OPEN','2025-01-04',NULL);
INSERT INTO work_order_lines(work_order_id,service_id,quantity,unit_price) VALUES
(1,1,1,150.00),(1,2,1,90.00),(2,3,2,120.00),(3,2,1,90.00);

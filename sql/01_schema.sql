-- PartsOps: synthetic marketplace + service orders. Run in a dedicated, empty schema.
-- Every table uses InnoDB and UTF-8. No real identifiers or customer data.
CREATE TABLE customers (
    customer_id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    customer_code VARCHAR(30) NOT NULL UNIQUE,
    customer_type ENUM('PF','PJ') NOT NULL,
    display_name VARCHAR(100) NOT NULL,
    legal_name VARCHAR(140),
    CHECK ((customer_type = 'PF' AND legal_name IS NULL)
        OR (customer_type = 'PJ' AND legal_name IS NOT NULL))
) ENGINE=InnoDB;
CREATE TABLE suppliers (
    supplier_id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL UNIQUE
) ENGINE=InnoDB;
CREATE TABLE products (
    product_id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    sku VARCHAR(30) NOT NULL UNIQUE,
    name VARCHAR(100) NOT NULL,
    supplier_id INT UNSIGNED NOT NULL,
    price DECIMAL(12,2) NOT NULL CHECK (price > 0),
    FOREIGN KEY (supplier_id) REFERENCES suppliers(supplier_id)
) ENGINE=InnoDB;
CREATE TABLE inventory (
    product_id INT UNSIGNED PRIMARY KEY,
    quantity INT NOT NULL CHECK (quantity >= 0),
    updated_at TIMESTAMP(6) DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    FOREIGN KEY (product_id) REFERENCES products(product_id)
) ENGINE=InnoDB;
CREATE TABLE sales_orders (
    order_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    customer_id INT UNSIGNED NOT NULL,
    request_key VARCHAR(64) COLLATE utf8mb4_0900_bin NOT NULL UNIQUE,
    status ENUM('DRAFT','CONFIRMED','CANCELLED') NOT NULL DEFAULT 'DRAFT',
    created_at TIMESTAMP(6) DEFAULT CURRENT_TIMESTAMP(6),
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
) ENGINE=InnoDB;
CREATE TABLE order_items (
    order_id BIGINT UNSIGNED NOT NULL,
    product_id INT UNSIGNED NOT NULL,
    quantity INT NOT NULL CHECK (quantity BETWEEN 1 AND 1000),
    unit_price DECIMAL(12,2) NOT NULL CHECK (unit_price > 0),
    PRIMARY KEY (order_id, product_id),
    FOREIGN KEY (order_id) REFERENCES sales_orders(order_id),
    FOREIGN KEY (product_id) REFERENCES products(product_id)
) ENGINE=InnoDB;
CREATE TABLE payments (
    payment_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    order_id BIGINT UNSIGNED NOT NULL,
    method ENUM('PIX','CARD','BOLETO') NOT NULL,
    status ENUM('PENDING','PAID','REFUNDED') NOT NULL,
    amount DECIMAL(14,2) NOT NULL CHECK (amount > 0),
    FOREIGN KEY (order_id) REFERENCES sales_orders(order_id)
) ENGINE=InnoDB;
CREATE TABLE shipments (
    shipment_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    order_id BIGINT UNSIGNED NOT NULL UNIQUE,
    tracking_code VARCHAR(40) NOT NULL UNIQUE,
    status ENUM('PENDING','SHIPPED','DELIVERED','FAILED') NOT NULL,
    FOREIGN KEY (order_id) REFERENCES sales_orders(order_id)
) ENGINE=InnoDB;
CREATE TABLE stock_audit (
    audit_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    product_id INT UNSIGNED NOT NULL,
    old_quantity INT NOT NULL,
    new_quantity INT NOT NULL,
    changed_at TIMESTAMP(6) DEFAULT CURRENT_TIMESTAMP(6),
    FOREIGN KEY (product_id) REFERENCES products(product_id)
) ENGINE=InnoDB;
CREATE TABLE vehicles (
    vehicle_id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    customer_id INT UNSIGNED NOT NULL,
    vehicle_code VARCHAR(30) NOT NULL UNIQUE,
    model_label VARCHAR(60) NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
) ENGINE=InnoDB;
CREATE TABLE service_teams (
    team_id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(80) NOT NULL UNIQUE,
    specialty VARCHAR(80) NOT NULL
) ENGINE=InnoDB;
CREATE TABLE service_catalog (
    service_id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    title VARCHAR(100) NOT NULL UNIQUE,
    standard_price DECIMAL(12,2) NOT NULL CHECK (standard_price > 0)
) ENGINE=InnoDB;
CREATE TABLE work_orders (
    work_order_id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    vehicle_id INT UNSIGNED NOT NULL,
    team_id INT UNSIGNED NOT NULL,
    status ENUM('OPEN','AUTHORIZED','DONE','CANCELLED') NOT NULL,
    opened_at DATE NOT NULL,
    completed_at DATE,
    CHECK (completed_at IS NULL OR completed_at >= opened_at),
    CHECK ((status='DONE' AND completed_at IS NOT NULL)
        OR (status<>'DONE' AND completed_at IS NULL)),
    FOREIGN KEY (vehicle_id) REFERENCES vehicles(vehicle_id),
    FOREIGN KEY (team_id) REFERENCES service_teams(team_id)
) ENGINE=InnoDB;
CREATE TABLE work_order_lines (
    work_order_id INT UNSIGNED NOT NULL,
    service_id INT UNSIGNED NOT NULL,
    quantity INT NOT NULL CHECK (quantity BETWEEN 1 AND 1000),
    unit_price DECIMAL(12,2) NOT NULL CHECK (unit_price > 0),
    PRIMARY KEY (work_order_id, service_id),
    FOREIGN KEY (work_order_id) REFERENCES work_orders(work_order_id),
    FOREIGN KEY (service_id) REFERENCES service_catalog(service_id)
) ENGINE=InnoDB;
CREATE TABLE ops_events (
    event_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    order_id BIGINT UNSIGNED NOT NULL,
    event_type ENUM('CREATED','PAID','SHIPPED','DELIVERED','FAILED') NOT NULL,
    occurred_at DATETIME NOT NULL,
    source VARCHAR(30) NOT NULL,
    FOREIGN KEY (order_id) REFERENCES sales_orders(order_id)
) ENGINE=InnoDB;

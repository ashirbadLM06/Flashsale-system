CREATE DATABASE IF NOT EXISTS flash_sale_db;
USE flash_sale_db;

CREATE TABLE IF NOT EXISTS products (
  product_id INT PRIMARY KEY AUTO_INCREMENT,
  product_name VARCHAR(100) NOT NULL,
  description VARCHAR(255) NOT NULL DEFAULT '',
  price DECIMAL(10,2) NOT NULL CHECK (price >= 0),
  stock INT NOT NULL CHECK (stock >= 0)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS orders (
  order_id BIGINT PRIMARY KEY AUTO_INCREMENT,
  request_id VARCHAR(64) NOT NULL UNIQUE,
  customer_id INT NOT NULL,
  product_id INT NOT NULL,
  quantity INT NOT NULL CHECK (quantity > 0),
  unit_price DECIMAL(10,2) NOT NULL CHECK (unit_price >= 0),
  status VARCHAR(20) NOT NULL DEFAULT 'CONFIRMED',
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (product_id) REFERENCES products(product_id)
) ENGINE=InnoDB;

INSERT INTO products (product_name, description, price, stock)
SELECT 'Wireless Headphones', 'Low-latency audio · Flash deal', 999.00, 10
WHERE NOT EXISTS (SELECT 1 FROM products WHERE product_name='Wireless Headphones');
INSERT INTO products (product_name, description, price, stock)
SELECT 'Gaming Mouse', 'Precision sensor · Limited stock', 499.00, 5
WHERE NOT EXISTS (SELECT 1 FROM products WHERE product_name='Gaming Mouse');
INSERT INTO products (product_name, description, price, stock)
SELECT 'Mechanical Keyboard', 'Tactile switches · Sale price', 1499.00, 8
WHERE NOT EXISTS (SELECT 1 FROM products WHERE product_name='Mechanical Keyboard');
INSERT INTO products (product_name, description, price, stock)
SELECT 'Gaming Monitor', 'High refresh rate · Flash deal', 12999.00, 3
WHERE NOT EXISTS (SELECT 1 FROM products WHERE product_name='Gaming Monitor');

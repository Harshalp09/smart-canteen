-- ============================================================
-- SMART CANTEEN MANAGEMENT SYSTEM - FINAL DATABASE SCHEMA
-- MySQL 8.0+ | Fresh database for project version 3.0
-- Run this script in MySQL Workbench using an administrator account.
-- ============================================================

CREATE DATABASE IF NOT EXISTS smart_canteen_final_db
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE smart_canteen_final_db;

-- Dedicated application account. Change this password before use.
CREATE USER IF NOT EXISTS 'canteen_user'@'localhost' IDENTIFIED BY 'CanteenDB26SecureX9';
ALTER USER 'canteen_user'@'localhost' IDENTIFIED BY 'CanteenDB26SecureX9';
CREATE USER IF NOT EXISTS 'canteen_user'@'127.0.0.1' IDENTIFIED BY 'CanteenDB26SecureX9';
ALTER USER 'canteen_user'@'127.0.0.1' IDENTIFIED BY 'CanteenDB26SecureX9';
GRANT ALL PRIVILEGES ON smart_canteen_final_db.* TO 'canteen_user'@'localhost';
GRANT ALL PRIVILEGES ON smart_canteen_final_db.* TO 'canteen_user'@'127.0.0.1';
FLUSH PRIVILEGES;

CREATE TABLE IF NOT EXISTS users (
  id INT AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(120) NOT NULL,
  email VARCHAR(190) NOT NULL UNIQUE,
  phone VARCHAR(30) NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  role VARCHAR(20) NOT NULL DEFAULT 'customer',
  is_active BOOLEAN NOT NULL DEFAULT TRUE,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_users_role(role)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS chef_profiles (
  id INT AUTO_INCREMENT PRIMARY KEY,
  user_id INT NOT NULL UNIQUE,
  specialization VARCHAR(100) NOT NULL DEFAULT 'General',
  attendance_status VARCHAR(30) NOT NULL DEFAULT 'absent',
  is_on_break BOOLEAN NOT NULL DEFAULT FALSE,
  CONSTRAINT fk_chef_user FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS food_items (
  id INT AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(140) NOT NULL,
  category VARCHAR(80) NOT NULL DEFAULT 'Other',
  description TEXT NOT NULL,
  price DECIMAL(10,2) NOT NULL,
  image_url VARCHAR(500) NOT NULL DEFAULT '',
  chef_specialization VARCHAR(100) NOT NULL DEFAULT 'General',
  stock_qty INT NOT NULL DEFAULT 100,
  is_active BOOLEAN NOT NULL DEFAULT TRUE,
  chef_available BOOLEAN NOT NULL DEFAULT TRUE,
  is_trending BOOLEAN NOT NULL DEFAULT FALSE,
  prep_minutes INT NOT NULL DEFAULT 15,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_food_name(name), INDEX idx_food_category(category),
  CHECK(price > 0), CHECK(stock_qty >= 0)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS orders (
  id INT AUTO_INCREMENT PRIMARY KEY,
  token VARCHAR(30) NOT NULL UNIQUE,
  customer_id INT NOT NULL,
  table_code VARCHAR(30) NULL,
  status VARCHAR(30) NOT NULL DEFAULT 'pending',
  subtotal DECIMAL(10,2) NOT NULL,
  discount DECIMAL(10,2) NOT NULL DEFAULT 0,
  total DECIMAL(10,2) NOT NULL,
  payment_method VARCHAR(30) NOT NULL DEFAULT 'counter',
  payment_status VARCHAR(30) NOT NULL DEFAULT 'pending',
  special_instructions TEXT NOT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_orders_customer(customer_id), INDEX idx_orders_status(status), INDEX idx_orders_created(created_at),
  CONSTRAINT fk_order_customer FOREIGN KEY(customer_id) REFERENCES users(id),
  CHECK(subtotal >= 0), CHECK(discount >= 0), CHECK(total >= 0)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS order_items (
  id INT AUTO_INCREMENT PRIMARY KEY,
  order_id INT NOT NULL,
  food_id INT NOT NULL,
  food_name VARCHAR(140) NOT NULL,
  quantity INT NOT NULL,
  unit_price DECIMAL(10,2) NOT NULL,
  INDEX idx_order_items_order(order_id),
  CONSTRAINT fk_order_item_order FOREIGN KEY(order_id) REFERENCES orders(id) ON DELETE CASCADE,
  CONSTRAINT fk_order_item_food FOREIGN KEY(food_id) REFERENCES food_items(id),
  CHECK(quantity > 0), CHECK(unit_price >= 0)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS ingredients (
  id INT AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(140) NOT NULL UNIQUE,
  unit VARCHAR(30) NOT NULL DEFAULT 'unit',
  stock_qty DECIMAL(12,3) NOT NULL DEFAULT 0,
  reorder_level DECIMAL(12,3) NOT NULL DEFAULT 0,
  unit_cost DECIMAL(10,2) NOT NULL DEFAULT 0,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  CHECK(stock_qty >= 0), CHECK(reorder_level >= 0)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS recipe_ingredients (
  id INT AUTO_INCREMENT PRIMARY KEY,
  food_id INT NOT NULL,
  ingredient_id INT NOT NULL,
  quantity_required DECIMAL(12,3) NOT NULL,
  UNIQUE KEY uq_recipe_food_ingredient(food_id,ingredient_id),
  CONSTRAINT fk_recipe_food FOREIGN KEY(food_id) REFERENCES food_items(id) ON DELETE CASCADE,
  CONSTRAINT fk_recipe_ingredient FOREIGN KEY(ingredient_id) REFERENCES ingredients(id) ON DELETE CASCADE,
  CHECK(quantity_required > 0)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS stock_movements (
  id INT AUTO_INCREMENT PRIMARY KEY,
  ingredient_id INT NOT NULL,
  user_id INT NULL,
  movement_type VARCHAR(20) NOT NULL,
  quantity DECIMAL(12,3) NOT NULL,
  note VARCHAR(255) NOT NULL DEFAULT '',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_stock_movement_ingredient(ingredient_id),
  CONSTRAINT fk_movement_ingredient FOREIGN KEY(ingredient_id) REFERENCES ingredients(id),
  CONSTRAINT fk_movement_user FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS payments (
  id INT AUTO_INCREMENT PRIMARY KEY,
  order_id INT NOT NULL,
  provider_order_id VARCHAR(120) NULL,
  provider_payment_id VARCHAR(120) NULL,
  amount DECIMAL(10,2) NOT NULL,
  method VARCHAR(30) NOT NULL DEFAULT 'counter',
  status VARCHAR(30) NOT NULL DEFAULT 'created',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_payment_order(order_id),
  CONSTRAINT fk_payment_order FOREIGN KEY(order_id) REFERENCES orders(id),
  CHECK(amount >= 0)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS refresh_tokens (
  id INT AUTO_INCREMENT PRIMARY KEY,
  user_id INT NOT NULL,
  token_hash CHAR(64) NOT NULL UNIQUE,
  family_id CHAR(64) NOT NULL,
  expires_at DATETIME NOT NULL,
  revoked_at DATETIME NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_refresh_user(user_id), INDEX idx_refresh_family(family_id),
  CONSTRAINT fk_refresh_user FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS password_reset_tokens (
  id INT AUTO_INCREMENT PRIMARY KEY,
  user_id INT NOT NULL,
  token_hash CHAR(64) NOT NULL UNIQUE,
  expires_at DATETIME NOT NULL,
  used_at DATETIME NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_reset_user(user_id),
  CONSTRAINT fk_reset_user FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS feedback (
  id INT AUTO_INCREMENT PRIMARY KEY,
  customer_id INT NOT NULL,
  food_id INT NOT NULL,
  order_id INT NULL,
  rating INT NOT NULL,
  comment TEXT NOT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_feedback_customer FOREIGN KEY(customer_id) REFERENCES users(id),
  CONSTRAINT fk_feedback_food FOREIGN KEY(food_id) REFERENCES food_items(id),
  CONSTRAINT fk_feedback_order FOREIGN KEY(order_id) REFERENCES orders(id),
  CHECK(rating BETWEEN 1 AND 5)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS audit_logs (
  id INT AUTO_INCREMENT PRIMARY KEY,
  actor_id INT NULL,
  action VARCHAR(100) NOT NULL,
  entity_type VARCHAR(60) NOT NULL,
  entity_id VARCHAR(60) NOT NULL DEFAULT '',
  details TEXT NOT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_audit_actor(actor_id), INDEX idx_audit_created(created_at),
  CONSTRAINT fk_audit_actor FOREIGN KEY(actor_id) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB;

-- Verification
SHOW TABLES;
SELECT User, Host FROM mysql.user WHERE User='canteen_user';
SHOW GRANTS FOR 'canteen_user'@'localhost';

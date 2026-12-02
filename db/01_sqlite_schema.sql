-- Учебная автономная база SQLite, 7 таблиц из ТЗ.
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS roles (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 code TEXT NOT NULL UNIQUE CHECK(code IN ('admin','manager','user')),
 name TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS users (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 login TEXT NOT NULL UNIQUE CHECK(length(trim(login)) > 0),
 full_name TEXT NOT NULL CHECK(length(trim(full_name)) > 0),
 role_id INTEGER NOT NULL REFERENCES roles(id) ON DELETE RESTRICT
);
CREATE TABLE IF NOT EXISTS products (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 sku TEXT NOT NULL UNIQUE,
 category TEXT NOT NULL,
 name TEXT NOT NULL,
 manufacturer TEXT NOT NULL,
 composition TEXT NOT NULL,
 description TEXT NOT NULL DEFAULT '',
 price NUMERIC NOT NULL CHECK(price >= 0),
 image_path TEXT
);
CREATE TABLE IF NOT EXISTS sizes (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 size_label TEXT NOT NULL UNIQUE,
 sort_order INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS stock_items (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE RESTRICT,
 size_id INTEGER NOT NULL REFERENCES sizes(id) ON DELETE RESTRICT,
 quantity INTEGER NOT NULL DEFAULT 0 CHECK(quantity >= 0),
 UNIQUE(product_id,size_id)
);
CREATE TABLE IF NOT EXISTS orders (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
 order_date TEXT NOT NULL DEFAULT (date('now')),
 created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS order_items (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
 product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE RESTRICT,
 size_id INTEGER NOT NULL REFERENCES sizes(id) ON DELETE RESTRICT,
 quantity INTEGER NOT NULL CHECK(quantity > 0),
 unit_price NUMERIC NOT NULL CHECK(unit_price >= 0),
 UNIQUE(order_id,product_id,size_id)
);
CREATE INDEX IF NOT EXISTS idx_orders_date ON orders(order_date);
CREATE INDEX IF NOT EXISTS idx_order_items_product ON order_items(product_id);
CREATE INDEX IF NOT EXISTS idx_stock_product ON stock_items(product_id);

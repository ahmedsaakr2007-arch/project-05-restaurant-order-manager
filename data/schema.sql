-- Ember restaurant order manager: SQLite schema (24 tables). Times are local "YYYY-MM-DD HH:MM:SS" text.
PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS meta;
DROP TABLE IF EXISTS feedback;
DROP TABLE IF EXISTS waste_log;
DROP TABLE IF EXISTS voids;
DROP TABLE IF EXISTS stock_moves;
DROP TABLE IF EXISTS po_lines;
DROP TABLE IF EXISTS purchase_orders;
DROP TABLE IF EXISTS suppliers;
DROP TABLE IF EXISTS recipe_lines;
DROP TABLE IF EXISTS ingredients;
DROP TABLE IF EXISTS payments;
DROP TABLE IF EXISTS order_item_mods;
DROP TABLE IF EXISTS order_items;
DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS reservations;
DROP TABLE IF EXISTS promotions;
DROP TABLE IF EXISTS customers;
DROP TABLE IF EXISTS modifiers;
DROP TABLE IF EXISTS modifier_groups;
DROP TABLE IF EXISTS items;
DROP TABLE IF EXISTS categories;
DROP TABLE IF EXISTS tables;
DROP TABLE IF EXISTS areas;
DROP TABLE IF EXISTS shifts;
DROP TABLE IF EXISTS staff;

CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);

CREATE TABLE staff (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  role TEXT NOT NULL CHECK (role IN ('manager','server','cook','host')),
  pin TEXT NOT NULL,
  station TEXT NOT NULL DEFAULT '',
  hourly_wage REAL NOT NULL DEFAULT 0,
  color TEXT NOT NULL DEFAULT '#FF4C00',
  active INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE shifts (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  staff_id INTEGER NOT NULL REFERENCES staff(id),
  clock_in TEXT NOT NULL,
  clock_out TEXT,
  break_min INTEGER NOT NULL DEFAULT 0,
  note TEXT NOT NULL DEFAULT ''
);

CREATE TABLE areas (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL UNIQUE,
  color TEXT NOT NULL DEFAULT '#1D68B5'
);

CREATE TABLE tables (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  area_id INTEGER NOT NULL REFERENCES areas(id),
  label TEXT NOT NULL UNIQUE,
  seats INTEGER NOT NULL CHECK (seats BETWEEN 1 AND 20),
  shape TEXT NOT NULL DEFAULT 'square' CHECK (shape IN ('square','round','booth','bar')),
  x INTEGER NOT NULL, y INTEGER NOT NULL, w INTEGER NOT NULL DEFAULT 1, h INTEGER NOT NULL DEFAULT 1,
  cleaning INTEGER NOT NULL DEFAULT 0,
  active INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE categories (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL UNIQUE,
  color TEXT NOT NULL,
  station TEXT NOT NULL CHECK (station IN ('grill','fry','cold','pastry','bar','pass')),
  is_drink INTEGER NOT NULL DEFAULT 0,
  sort INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE items (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  category_id INTEGER NOT NULL REFERENCES categories(id),
  name TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '',
  price REAL NOT NULL CHECK (price >= 0),
  cost REAL NOT NULL DEFAULT 0,
  prep_min INTEGER NOT NULL DEFAULT 8,
  course INTEGER NOT NULL DEFAULT 1 CHECK (course BETWEEN 1 AND 3),
  tags TEXT NOT NULL DEFAULT '',
  calories INTEGER NOT NULL DEFAULT 0,
  tone TEXT NOT NULL DEFAULT '#FF9367',
  active INTEGER NOT NULL DEFAULT 1,
  eighty_six INTEGER NOT NULL DEFAULT 0,
  UNIQUE (category_id, name)
);

CREATE TABLE modifier_groups (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  item_id INTEGER NOT NULL REFERENCES items(id) ON DELETE CASCADE,
  name TEXT NOT NULL,
  required INTEGER NOT NULL DEFAULT 0,
  max_pick INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE modifiers (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  group_id INTEGER NOT NULL REFERENCES modifier_groups(id) ON DELETE CASCADE,
  name TEXT NOT NULL,
  price REAL NOT NULL DEFAULT 0
);

CREATE TABLE customers (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  phone TEXT NOT NULL,
  email TEXT NOT NULL DEFAULT '',
  points INTEGER NOT NULL DEFAULT 0,
  visits INTEGER NOT NULL DEFAULT 0,
  allergies TEXT NOT NULL DEFAULT '',
  notes TEXT NOT NULL DEFAULT '',
  vip INTEGER NOT NULL DEFAULT 0,
  owner TEXT NOT NULL DEFAULT ''   -- '' = the demo's own data, else a visitor id
);

CREATE TABLE promotions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  code TEXT NOT NULL UNIQUE,
  name TEXT NOT NULL,
  percent REAL NOT NULL CHECK (percent > 0 AND percent <= 100),
  min_total REAL NOT NULL DEFAULT 0,
  drinks_only INTEGER NOT NULL DEFAULT 0,
  active INTEGER NOT NULL DEFAULT 1,
  uses INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE reservations (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  customer_id INTEGER REFERENCES customers(id),
  guest_name TEXT NOT NULL,
  phone TEXT NOT NULL DEFAULT '',
  party INTEGER NOT NULL CHECK (party BETWEEN 1 AND 20),
  day TEXT NOT NULL,
  at TEXT NOT NULL,
  table_id INTEGER REFERENCES tables(id),
  status TEXT NOT NULL DEFAULT 'booked' CHECK (status IN ('booked','seated','done','cancelled','no_show')),
  occasion TEXT NOT NULL DEFAULT '',
  note TEXT NOT NULL DEFAULT '',
  source TEXT NOT NULL DEFAULT 'phone',
  created_at TEXT NOT NULL,
  owner TEXT NOT NULL DEFAULT ''
);

CREATE TABLE orders (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  code TEXT NOT NULL UNIQUE,
  kind TEXT NOT NULL CHECK (kind IN ('dine_in','takeout','delivery','online')),
  table_id INTEGER REFERENCES tables(id),
  server_id INTEGER REFERENCES staff(id),
  customer_id INTEGER REFERENCES customers(id),
  reservation_id INTEGER REFERENCES reservations(id),
  guest_name TEXT NOT NULL DEFAULT '',
  guests INTEGER NOT NULL DEFAULT 1,
  status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','sent','served','paid','void')),
  opened_at TEXT NOT NULL,
  closed_at TEXT,
  promo_id INTEGER REFERENCES promotions(id),
  discount_pct REAL NOT NULL DEFAULT 0,
  discount_reason TEXT NOT NULL DEFAULT '',
  redeemed_points INTEGER NOT NULL DEFAULT 0,
  pickup_at TEXT,
  note TEXT NOT NULL DEFAULT '',
  source TEXT NOT NULL DEFAULT 'pos',
  owner TEXT NOT NULL DEFAULT ''
);

CREATE TABLE order_items (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
  item_id INTEGER NOT NULL REFERENCES items(id),
  name TEXT NOT NULL,
  price REAL NOT NULL,
  qty INTEGER NOT NULL DEFAULT 1 CHECK (qty BETWEEN 1 AND 50),
  course INTEGER NOT NULL DEFAULT 1,
  seat INTEGER NOT NULL DEFAULT 0,
  station TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','held','fired','ready','served','void')),
  note TEXT NOT NULL DEFAULT '',
  added_at TEXT NOT NULL,
  fired_at TEXT,
  ready_at TEXT,
  served_at TEXT,
  paid INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE order_item_mods (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  order_item_id INTEGER NOT NULL REFERENCES order_items(id) ON DELETE CASCADE,
  name TEXT NOT NULL,
  price REAL NOT NULL DEFAULT 0
);

CREATE TABLE payments (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  order_id INTEGER NOT NULL REFERENCES orders(id),
  method TEXT NOT NULL CHECK (method IN ('card','cash','wallet','gift')),
  amount REAL NOT NULL CHECK (amount > 0),
  tip REAL NOT NULL DEFAULT 0,
  at TEXT NOT NULL,
  staff_id INTEGER REFERENCES staff(id),
  seat INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE ingredients (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL UNIQUE,
  unit TEXT NOT NULL,
  stock REAL NOT NULL DEFAULT 0,
  par REAL NOT NULL DEFAULT 0,
  unit_cost REAL NOT NULL DEFAULT 0,
  supplier_id INTEGER REFERENCES suppliers(id),
  shelf_days INTEGER NOT NULL DEFAULT 5
);

CREATE TABLE recipe_lines (
  item_id INTEGER NOT NULL REFERENCES items(id) ON DELETE CASCADE,
  ingredient_id INTEGER NOT NULL REFERENCES ingredients(id),
  qty REAL NOT NULL CHECK (qty > 0),
  PRIMARY KEY (item_id, ingredient_id)
);

CREATE TABLE suppliers (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL UNIQUE,
  contact TEXT NOT NULL DEFAULT '',
  phone TEXT NOT NULL DEFAULT '',
  lead_days INTEGER NOT NULL DEFAULT 2
);

CREATE TABLE purchase_orders (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  supplier_id INTEGER NOT NULL REFERENCES suppliers(id),
  status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','sent','received','cancelled')),
  created_at TEXT NOT NULL,
  received_at TEXT,
  note TEXT NOT NULL DEFAULT ''
);

CREATE TABLE po_lines (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  po_id INTEGER NOT NULL REFERENCES purchase_orders(id) ON DELETE CASCADE,
  ingredient_id INTEGER NOT NULL REFERENCES ingredients(id),
  qty REAL NOT NULL CHECK (qty > 0),
  unit_cost REAL NOT NULL DEFAULT 0
);

CREATE TABLE stock_moves (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ingredient_id INTEGER NOT NULL REFERENCES ingredients(id),
  delta REAL NOT NULL,
  reason TEXT NOT NULL,
  ref TEXT NOT NULL DEFAULT '',
  at TEXT NOT NULL
);

CREATE TABLE voids (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  order_id INTEGER NOT NULL REFERENCES orders(id),
  order_item_id INTEGER REFERENCES order_items(id),
  amount REAL NOT NULL DEFAULT 0,
  reason TEXT NOT NULL,
  staff_id INTEGER REFERENCES staff(id),
  approved_by INTEGER REFERENCES staff(id),
  at TEXT NOT NULL
);

CREATE TABLE waste_log (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ingredient_id INTEGER REFERENCES ingredients(id),
  item_id INTEGER REFERENCES items(id),
  qty REAL NOT NULL,
  reason TEXT NOT NULL,
  cost REAL NOT NULL DEFAULT 0,
  staff_id INTEGER REFERENCES staff(id),
  at TEXT NOT NULL
);

CREATE TABLE feedback (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  order_id INTEGER NOT NULL UNIQUE REFERENCES orders(id),
  customer_id INTEGER REFERENCES customers(id),
  rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
  comment TEXT NOT NULL DEFAULT '',
  at TEXT NOT NULL
);

CREATE INDEX idx_oi_order ON order_items(order_id);
CREATE INDEX idx_oi_status ON order_items(status);
CREATE INDEX idx_orders_status ON orders(status, opened_at);
CREATE INDEX idx_pay_order ON payments(order_id);
CREATE INDEX idx_res_day ON reservations(day, at);
CREATE INDEX idx_moves_ing ON stock_moves(ingredient_id, at);

-- One customer record per phone per visitor: two visitors may type the same
-- number without colliding.
CREATE UNIQUE INDEX IF NOT EXISTS ux_customers_phone_owner ON customers(phone, owner);

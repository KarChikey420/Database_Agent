import argparse
from pathlib import Path
import sqlite3

SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS customers (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT, city TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL, price NUMERIC NOT NULL
);
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY, customer_id INTEGER NOT NULL REFERENCES customers(id),
    ordered_at DATE NOT NULL, status TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS order_items (
    order_id INTEGER NOT NULL REFERENCES orders(id), product_id INTEGER NOT NULL REFERENCES products(id),
    quantity INTEGER NOT NULL, unit_price NUMERIC NOT NULL, PRIMARY KEY(order_id, product_id)
);
CREATE INDEX IF NOT EXISTS orders_customer ON orders(customer_id);
INSERT OR IGNORE INTO customers VALUES
    (1, 'Northwind Studio', 'studio@example.test', 'Pune'),
    (2, 'Maple Supply', 'supply@example.test', 'Mumbai'),
    (3, 'Orbit Works', 'orbit@example.test', 'Bengaluru');
INSERT OR IGNORE INTO products VALUES
    (1, 'Desk lamp', 40), (2, 'Monitor stand', 65), (3, 'Notebook', 8);
INSERT OR IGNORE INTO orders VALUES
    (1, 1, '2025-06-01', 'completed'), (2, 1, '2025-06-14', 'completed'),
    (3, 2, '2025-06-20', 'pending'), (4, 3, '2025-06-22', 'completed');
INSERT OR IGNORE INTO order_items VALUES (1, 1, 2, 40), (1, 3, 4, 8), (2, 2, 1, 65), (3, 3, 3, 8), (4, 1, 1, 40);
"""


def seed(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(path) as db:
        db.executescript(SCHEMA)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("path", nargs="?", type=Path, default=Path(__file__).resolve().parents[1] / "data" / "demo.db")
    path = parser.parse_args().path
    seed(path)
    print(path)

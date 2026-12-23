import sqlite3
from pathlib import Path
from datetime import date, timedelta

# --------------------------------------------------
# 1. Database configuration
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "data" / "cedartech.db"

DB_PATH.parent.mkdir(parents=True, exist_ok=True)


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


# --------------------------------------------------
# 2. Create database tables
# --------------------------------------------------

def create_tables():

    conn = get_connection()

    conn.executescript("""
        CREATE TABLE IF NOT EXISTS products (
            product_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            brand TEXT NOT NULL,
            price REAL NOT NULL CHECK(price >= 0),
            color TEXT,
            warranty_months INTEGER NOT NULL,
            catalog_stock INTEGER NOT NULL
        );

        CREATE TABLE IF NOT EXISTS inventory (
            product_id TEXT PRIMARY KEY,
            available_stock INTEGER NOT NULL
                CHECK(available_stock >= 0),
            last_updated TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(product_id)
                REFERENCES products(product_id)
        );

        CREATE TABLE IF NOT EXISTS customers (
            customer_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            phone TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS orders (
            order_id TEXT PRIMARY KEY,
            customer_id TEXT NOT NULL,
            product_id TEXT NOT NULL,
            quantity INTEGER NOT NULL CHECK(quantity > 0),
            order_date TEXT NOT NULL,
            status TEXT NOT NULL,
            delivery_date TEXT,
            payment_status TEXT NOT NULL,
            FOREIGN KEY(customer_id)
                REFERENCES customers(customer_id),
            FOREIGN KEY(product_id)
                REFERENCES products(product_id)
        );

        CREATE TABLE IF NOT EXISTS promotions (
            promotion_id TEXT PRIMARY KEY,
            product_id TEXT NOT NULL,
            discount_percent REAL NOT NULL
                CHECK(discount_percent BETWEEN 0 AND 100),
            active INTEGER DEFAULT 1,
            expiry_date TEXT NOT NULL,
            FOREIGN KEY(product_id)
                REFERENCES products(product_id)
        );

        CREATE TABLE IF NOT EXISTS support_tickets (
            ticket_id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id TEXT,
            order_id TEXT,
            issue_type TEXT NOT NULL,
            description TEXT NOT NULL,
            escalation_reason TEXT NOT NULL,
            status TEXT DEFAULT 'Open',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(customer_id)
                REFERENCES customers(customer_id),
            FOREIGN KEY(order_id)
                REFERENCES orders(order_id)
        );

        CREATE TABLE IF NOT EXISTS agent_logs (
            log_id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT DEFAULT CURRENT_TIMESTAMP,
            intent TEXT,
            tool_name TEXT,
            outcome TEXT,
            response_time REAL,
            error_type TEXT,
            escalated INTEGER DEFAULT 0
        );
    """)

    conn.commit()
    conn.close()

    print("[OK] Database tables created.")


# --------------------------------------------------
# 3. Insert product data
# --------------------------------------------------

def seed_products():

    products = [
        ("P001", "Samsung Galaxy S25", "Smartphones",
         "Samsung", 799, "Black", 24, 12),

        ("P002", "iPhone 16", "Smartphones",
         "Apple", 899, "Blue", 12, 7),

        ("P003", "iPhone 16 Pro", "Smartphones",
         "Apple", 1099, "Black", 12, 5),

        ("P004", "Samsung Galaxy A56", "Smartphones",
         "Samsung", 399, "Gray", 24, 15),

        ("P005", "Google Pixel 9", "Smartphones",
         "Google", 699, "White", 12, 6),

        ("P006", "Dell Inspiron 15", "Laptops",
         "Dell", 650, "Silver", 24, 10),

        ("P007", "HP Pavilion 15", "Laptops",
         "HP", 720, "Silver", 12, 8),

        ("P008", "MacBook Air M3", "Laptops",
         "Apple", 1199, "Midnight", 12, 4),

        ("P009", "Lenovo IdeaPad Slim 5", "Laptops",
         "Lenovo", 680, "Gray", 24, 9),

        ("P010", "ASUS VivoBook 15", "Laptops",
         "ASUS", 580, "Blue", 12, 11),

        ("P011", "Sony WH-1000XM5", "Headphones",
         "Sony", 349, "Black", 12, 8),

        ("P012", "Apple AirPods Pro 2", "Headphones",
         "Apple", 249, "White", 12, 14),

        ("P013", "JBL Tune 770NC", "Headphones",
         "JBL", 99, "Blue", 12, 20),

        ("P014", "Samsung Galaxy Buds3", "Headphones",
         "Samsung", 149, "White", 12, 10),

        ("P015", "Anker Power Bank 20000mAh", "Accessories",
         "Anker", 49, "Black", 12, 25),

        ("P016", "Logitech MX Master 3S", "Accessories",
         "Logitech", 99, "Black", 12, 13),

        ("P017", "Samsung 45W USB-C Charger", "Accessories",
         "Samsung", 39, "Black", 12, 30),

        ("P018", "Apple USB-C Charger", "Accessories",
         "Apple", 29, "White", 12, 18),

        ("P019", "Samsung Galaxy Tab S10", "Tablets",
         "Samsung", 849, "Gray", 24, 5),

        ("P020", "Apple iPad Air", "Tablets",
         "Apple", 599, "Blue", 12, 8)
    ]

    conn = get_connection()

    conn.executemany("""
        INSERT OR IGNORE INTO products
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, products)

    conn.commit()
    conn.close()

    print("[OK] 20 sample products seeded.")


# --------------------------------------------------
# 4. Insert live inventory data
# --------------------------------------------------

def seed_inventory():

    inventory = [
        ("P001", 12),
        ("P002", 7),
        ("P003", 5),
        ("P004", 15),
        ("P005", 6),
        ("P006", 10),
        ("P007", 8),
        ("P008", 4),
        ("P009", 9),
        ("P010", 11),

        # Intentional data inconsistency:
        # Catalog stock = 8, live stock = 0
        ("P011", 0),

        ("P012", 14),
        ("P013", 20),
        ("P014", 10),
        ("P015", 25),
        ("P016", 13),
        ("P017", 30),
        ("P018", 18),
        ("P019", 5),
        ("P020", 8)
    ]

    conn = get_connection()

    conn.executemany("""
        INSERT OR IGNORE INTO inventory
        (product_id, available_stock)
        VALUES (?, ?)
    """, inventory)

    conn.commit()
    conn.close()

    print("[OK] 20 inventory records seeded.")


# --------------------------------------------------
# 5. Insert fictional customers
# --------------------------------------------------

def seed_customers():

    customers = [
        ("C001", "Ali Hassan",
         "ali@example.com", "DEMO-001"),

        ("C002", "Maya Khalil",
         "maya@example.com", "DEMO-002"),

        ("C003", "Omar Saleh",
         "omar@example.com", "DEMO-003"),

        ("C004", "Nour Ahmad",
         "nour@example.com", "DEMO-004"),

        ("C005", "Karim Ibrahim",
         "karim@example.com", "DEMO-005"),

        ("C006", "Sara Mansour",
         "sara@example.com", "DEMO-006"),

        ("C007", "Rami Nasser",
         "rami@example.com", "DEMO-007"),

        ("C008", "Lina Abbas",
         "lina@example.com", "DEMO-008"),

        ("C009", "Hadi Youssef",
         "hadi@example.com", "DEMO-009"),

        ("C010", "Jana Hamdan",
         "jana@example.com", "DEMO-010")
    ]

    conn = get_connection()

    conn.executemany("""
        INSERT OR IGNORE INTO customers
        VALUES (?, ?, ?, ?)
    """, customers)

    conn.commit()
    conn.close()

    print("[OK] 10 fictional customers seeded.")


# --------------------------------------------------
# 6. Insert order data
# --------------------------------------------------

def seed_orders():

    today = date.today()

    def days_ago(days):
        return (today - timedelta(days=days)).isoformat()

    def days_ahead(days):
        return (today + timedelta(days=days)).isoformat()

    orders = [
        ("CT-1045", "C001", "P001", 1,
         days_ago(2), "Out for delivery",
         days_ahead(1), "Paid"),

        ("CT-1046", "C002", "P002", 1,
         days_ago(5), "Delivered",
         days_ago(3), "Paid"),

        ("CT-1047", "C003", "P006", 1,
         days_ago(1), "Processing",
         days_ahead(3), "Paid"),

        ("CT-1048", "C004", "P011", 1,
         days_ago(7), "Delivered",
         days_ago(5), "Paid"),

        ("CT-1049", "C005", "P008", 1,
         days_ago(25), "Delivered",
         days_ago(22), "Paid"),

        ("CT-1050", "C006", "P012", 2,
         days_ago(3), "Shipped",
         days_ahead(2), "Paid"),

        ("CT-1051", "C007", "P015", 1,
         days_ago(1), "Cancelled",
         None, "Refunded"),

        ("CT-1052", "C008", "P007", 1,
         days_ago(10), "Delivered",
         days_ago(8), "Paid"),

        ("CT-1053", "C009", "P019", 1,
         days_ago(2), "Delayed",
         None, "Paid"),

        ("CT-1054", "C010", "P020", 1,
         days_ago(1), "Pending",
         None, "Pending"),

        ("CT-1055", "C001", "P016", 1,
         days_ago(8), "Delivered",
         days_ago(6), "Paid"),

        ("CT-1056", "C002", "P017", 2,
         days_ago(3), "Shipped",
         days_ahead(1), "Paid"),

        ("CT-1057", "C003", "P013", 1,
         days_ago(4), "Delivered",
         days_ago(2), "Paid"),

        ("CT-1058", "C004", "P009", 1,
         days_ago(2), "Processing",
         days_ahead(4), "Paid"),

        ("CT-1059", "C005", "P003", 1,
         days_ago(6), "Delivered",
         days_ago(4), "Paid")
    ]

    conn = get_connection()

    conn.executemany("""
        INSERT OR IGNORE INTO orders
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, orders)

    conn.commit()
    conn.close()

    print("[OK] 15 sample orders seeded.")


# --------------------------------------------------
# 7. Insert promotion data
# --------------------------------------------------

def seed_promotions():

    today = date.today()

    future_date = (
        today + timedelta(days=30)
    ).isoformat()

    expired_date = (
        today - timedelta(days=5)
    ).isoformat()

    promotions = [
        ("PR001", "P004", 10, 1, future_date),
        ("PR002", "P006", 15, 1, future_date),
        ("PR003", "P013", 20, 1, future_date),

        # Expired promotion
        ("PR004", "P002", 25, 0, expired_date),

        ("PR005", "P015", 10, 1, future_date)
    ]

    conn = get_connection()

    conn.executemany("""
        INSERT OR IGNORE INTO promotions
        VALUES (?, ?, ?, ?, ?)
    """, promotions)

    conn.commit()
    conn.close()

    print("[OK] 5 sample promotions seeded.")


# --------------------------------------------------
# 8. Display database summary
# --------------------------------------------------

def display_summary():

    conn = get_connection()

    tables = [
        "products",
        "inventory",
        "customers",
        "orders",
        "promotions",
        "support_tickets",
        "agent_logs"
    ]

    print("\n" + "=" * 50)
    print("CEDARTECH DATABASE SUMMARY")
    print("=" * 50)

    for table in tables:
        count = conn.execute(
            f"SELECT COUNT(*) FROM {table}"
        ).fetchone()[0]

        print(f"{table:20s}: {count} records")

    print("=" * 50)
    print("Database location:", DB_PATH)

    conn.close()


# --------------------------------------------------
# 9. Initialize the complete database
# --------------------------------------------------

def initialize_database():

    create_tables()
    seed_products()
    seed_inventory()
    seed_customers()
    seed_orders()
    seed_promotions()
    display_summary()


if __name__ == "__main__":
    initialize_database()
    print("\nDatabase initialized successfully!")

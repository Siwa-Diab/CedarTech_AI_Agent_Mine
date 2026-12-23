from database import get_connection, DB_PATH


def test_database_exists():
    assert DB_PATH.exists()


def test_products_exist():

    conn = get_connection()

    count = conn.execute(
        "SELECT COUNT(*) FROM products"
    ).fetchone()[0]

    conn.close()

    assert count >= 20


def test_product_price():

    conn = get_connection()

    product = conn.execute("""
        SELECT price
        FROM products
        WHERE product_id = ?
    """, ("P001",)).fetchone()

    conn.close()

    assert product is not None
    assert product["price"] == 799


def test_inventory():

    conn = get_connection()

    inventory = conn.execute("""
        SELECT available_stock
        FROM inventory
        WHERE product_id = ?
    """, ("P001",)).fetchone()

    conn.close()

    assert inventory["available_stock"] == 12


def test_inventory_conflict():

    conn = get_connection()

    result = conn.execute("""
        SELECT
            p.catalog_stock,
            i.available_stock
        FROM products p
        JOIN inventory i
            ON p.product_id = i.product_id
        WHERE p.product_id = ?
    """, ("P011",)).fetchone()

    conn.close()

    assert result["catalog_stock"] == 8
    assert result["available_stock"] == 0


def test_order_tracking():

    conn = get_connection()

    order = conn.execute("""
        SELECT status, customer_id
        FROM orders
        WHERE order_id = ?
    """, ("CT-1045",)).fetchone()

    conn.close()

    assert order is not None
    assert order["status"] == "Out for delivery"
    assert order["customer_id"] == "C001"


def test_expired_promotion():

    conn = get_connection()

    promotion = conn.execute("""
        SELECT active
        FROM promotions
        WHERE promotion_id = ?
    """, ("PR004",)).fetchone()

    conn.close()

    assert promotion["active"] == 0


def test_database_integrity():

    conn = get_connection()

    violations = conn.execute(
        "PRAGMA foreign_key_check"
    ).fetchall()

    conn.close()

    assert len(violations) == 0

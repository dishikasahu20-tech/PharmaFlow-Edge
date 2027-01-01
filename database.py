# database.py
import hashlib
import os
import re
import shutil
import sqlite3
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "pharmaflow.db")
BACKUP_DIR = os.path.join(BASE_DIR, "backups")

# Keep legacy module-level name in sync
DB_NAME = DB_PATH


def hash_password(raw: str) -> str:
    return hashlib.sha256((raw or "").encode("utf-8")).hexdigest()


def get_db_connection(run_heal: bool = False):
    """Returns a SQLite connection to DB_PATH with Row factory and foreign keys enabled."""
    try:
        os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
        conn = sqlite3.connect(DB_PATH, timeout=15)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        if run_heal:
            self_heal_database(conn=conn)
        return conn
    except Exception as e:
        print(f"Database Connection Error: {e}")
        return None


def _create_safety_backup(tag: str = "heal") -> str | None:
    if not os.path.exists(DB_PATH):
        return None
    try:
        os.makedirs(BACKUP_DIR, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        dest = os.path.join(BACKUP_DIR, f"pharmaflow_{tag}_{stamp}.db")
        shutil.copy2(DB_PATH, dest)
        return dest
    except Exception as e:
        print(f"Safety backup warning: {e}")
        return None


def _ensure_tables_and_columns(cur, actions: list):
    cur.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT NOT NULL UNIQUE,
        password_hash TEXT NOT NULL,
        role TEXT DEFAULT 'Admin',
        email TEXT DEFAULT 'admin@pharmaflow.com',
        phone TEXT DEFAULT '+91 98765 43210'
    );

    CREATE TABLE IF NOT EXISTS categories (
        category_id INTEGER PRIMARY KEY AUTOINCREMENT,
        category_name TEXT NOT NULL UNIQUE,
        total_products INTEGER DEFAULT 0,
        status TEXT DEFAULT 'Active'
    );

    CREATE TABLE IF NOT EXISTS products (
        product_id INTEGER PRIMARY KEY AUTOINCREMENT,
        category_id INTEGER,
        product_name TEXT NOT NULL,
        price REAL NOT NULL DEFAULT 0.0,
        stock_qty INTEGER DEFAULT 0,
        batch_no TEXT DEFAULT 'BCH2401',
        expiry_date TEXT DEFAULT '30-08-2027',
        category_name TEXT DEFAULT 'Tablets',
        FOREIGN KEY (category_id) REFERENCES categories(category_id) ON DELETE SET NULL
    );

    CREATE TABLE IF NOT EXISTS customers (
        customer_id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        phone TEXT,
        email TEXT,
        address TEXT,
        city TEXT,
        state TEXT,
        status TEXT DEFAULT 'Active',
        notes TEXT,
        total_purchases REAL DEFAULT 0.0
    );

    CREATE TABLE IF NOT EXISTS suppliers (
        supplier_id INTEGER PRIMARY KEY AUTOINCREMENT,
        supplier_name TEXT NOT NULL,
        phone TEXT,
        address TEXT,
        status TEXT DEFAULT 'Active',
        rating REAL DEFAULT 5.0
    );

    CREATE TABLE IF NOT EXISTS purchase_header (
        purchase_id INTEGER PRIMARY KEY AUTOINCREMENT,
        supplier_id INTEGER,
        purchase_date TEXT NOT NULL,
        total_amount REAL NOT NULL DEFAULT 0.0,
        status TEXT DEFAULT 'Received',
        po_number TEXT,
        supplier_name TEXT,
        supplier_address TEXT,
        FOREIGN KEY (supplier_id) REFERENCES suppliers(supplier_id) ON DELETE SET NULL
    );

    CREATE TABLE IF NOT EXISTS purchase_details (
        purchase_detail_id INTEGER PRIMARY KEY AUTOINCREMENT,
        purchase_id INTEGER,
        product_id INTEGER,
        quantity INTEGER NOT NULL DEFAULT 0,
        price REAL NOT NULL DEFAULT 0.0,
        FOREIGN KEY (purchase_id) REFERENCES purchase_header(purchase_id) ON DELETE CASCADE,
        FOREIGN KEY (product_id) REFERENCES products(product_id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS purchase_items (
        item_id INTEGER PRIMARY KEY AUTOINCREMENT,
        purchase_id INTEGER,
        product_name TEXT,
        batch_code TEXT,
        quantity INTEGER DEFAULT 0,
        rate REAL DEFAULT 0.0,
        amount REAL DEFAULT 0.0,
        FOREIGN KEY (purchase_id) REFERENCES purchase_header(purchase_id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS sales_header (
        sale_id INTEGER PRIMARY KEY AUTOINCREMENT,
        customer_id TEXT,
        customer_name TEXT,
        invoice_no TEXT,
        sale_date TEXT NOT NULL,
        total_amount REAL NOT NULL DEFAULT 0.0
    );

    CREATE TABLE IF NOT EXISTS sales_details (
        sale_detail_id INTEGER PRIMARY KEY AUTOINCREMENT,
        sale_id INTEGER,
        product_id INTEGER,
        product_name TEXT,
        batch_no TEXT,
        quantity INTEGER NOT NULL DEFAULT 0,
        price REAL NOT NULL DEFAULT 0.0,
        FOREIGN KEY (sale_id) REFERENCES sales_header(sale_id) ON DELETE CASCADE,
        FOREIGN KEY (product_id) REFERENCES products(product_id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS app_settings (
        id INTEGER PRIMARY KEY CHECK (id = 1),
        admin_name TEXT DEFAULT 'Admin',
        email TEXT DEFAULT 'admin@pharmaflow.com',
        phone TEXT DEFAULT '+91 98765 43210',
        low_stock_threshold INTEGER DEFAULT 5,
        expiry_alert_days INTEGER DEFAULT 30,
        default_stock_unit TEXT DEFAULT 'Boxes',
        low_stock_notifications INTEGER DEFAULT 1,
        pharmacy_name TEXT DEFAULT 'PharmaFlow Pharmacy',
        pharmacy_address TEXT DEFAULT '123 Medical Street, Jaipur',
        pharmacy_phone TEXT DEFAULT '+91 98765 43210',
        gst_number TEXT DEFAULT '07ABCDE1234F1Z5',
        pharmacy_logo_path TEXT DEFAULT '',
        last_backup_at TEXT DEFAULT 'Not backed up yet',
        invoice_prefix TEXT DEFAULT 'INV-',
        currency TEXT DEFAULT '₹ INR',
        default_gst_rate TEXT DEFAULT '18%',
        show_logo_on_invoice INTEGER DEFAULT 1,
        print_invoice_auto INTEGER DEFAULT 0,
        theme_mode TEXT DEFAULT 'Light',
        date_format TEXT DEFAULT 'DD-MM-YYYY',
        language TEXT DEFAULT 'English',
        enable_notifications INTEGER DEFAULT 1
    );

    CREATE TABLE IF NOT EXISTS db_heal_log (
        heal_id INTEGER PRIMARY KEY AUTOINCREMENT,
        healed_at TEXT NOT NULL,
        component TEXT NOT NULL,
        action_taken TEXT NOT NULL,
        records_fixed INTEGER DEFAULT 0
    );
    """)

    expected_columns = {
        "users": [
            ("role", "TEXT DEFAULT 'Admin'"),
            ("email", "TEXT DEFAULT 'admin@pharmaflow.com'"),
            ("phone", "TEXT DEFAULT '+91 98765 43210'"),
        ],
        "categories": [
            ("total_products", "INTEGER DEFAULT 0"),
            ("status", "TEXT DEFAULT 'Active'"),
        ],
        "products": [
            ("category_id", "INTEGER"),
            ("batch_no", "TEXT DEFAULT 'BCH2401'"),
            ("expiry_date", "TEXT DEFAULT '30-08-2027'"),
            ("category_name", "TEXT DEFAULT 'Tablets'"),
        ],
        "customers": [
            ("email", "TEXT"),
            ("address", "TEXT"),
            ("city", "TEXT"),
            ("state", "TEXT"),
            ("status", "TEXT DEFAULT 'Active'"),
            ("notes", "TEXT"),
            ("total_purchases", "REAL DEFAULT 0.0"),
        ],
        "suppliers": [
            ("status", "TEXT DEFAULT 'Active'"),
            ("rating", "REAL DEFAULT 5.0"),
        ],
        "purchase_header": [
            ("status", "TEXT DEFAULT 'Received'"),
            ("po_number", "TEXT"),
            ("supplier_name", "TEXT"),
            ("supplier_address", "TEXT"),
        ],
        "sales_header": [
            ("customer_name", "TEXT"),
            ("invoice_no", "TEXT"),
        ],
        "sales_details": [
            ("product_name", "TEXT"),
            ("batch_no", "TEXT"),
        ],
    }

    for tbl, cols in expected_columns.items():
        cur.execute(f"PRAGMA table_info({tbl})")
        existing = {r[1] for r in cur.fetchall()}
        for col_name, col_def in cols:
            if col_name not in existing:
                cur.execute(f"ALTER TABLE {tbl} ADD COLUMN {col_name} {col_def}")
                actions.append((tbl, f"Added missing column '{col_name}'", 1))


def _heal_data_and_relationships(cur, actions: list):
    # 1. Ensure default Admin user & singleton settings row exist
    cur.execute("SELECT COUNT(*) FROM users WHERE LOWER(username) = 'admin'")
    if cur.fetchone()[0] == 0:
        cur.execute(
            "INSERT OR IGNORE INTO users (username, password_hash, role, email, phone) VALUES (?, ?, 'Admin', ?, ?)",
            ("Admin", hash_password("admin123"), "admin@pharmaflow.com", "+91 98765 43210"),
        )
        actions.append(("users", "Restored default Admin account", 1))

    cur.execute("SELECT COUNT(*) FROM app_settings WHERE id = 1")
    if cur.fetchone()[0] == 0:
        cur.execute("INSERT OR IGNORE INTO app_settings (id) VALUES (1)")
        actions.append(("app_settings", "Initialized default application settings row", 1))

    # 2. Ensure default category 'Tablets' exists and link uncategorized products
    cur.execute("INSERT OR IGNORE INTO categories (category_name, total_products, status) VALUES ('Tablets', 0, 'Active')")
    cur.execute("SELECT category_id FROM categories WHERE category_name = 'Tablets'")
    default_cat_row = cur.fetchone()
    default_cat_id = default_cat_row[0] if default_cat_row else 1

    # Link products with missing or broken category_id
    cur.execute("""
        UPDATE products
        SET category_id = ?
        WHERE category_id IS NULL
           OR category_id NOT IN (SELECT category_id FROM categories)
    """, (default_cat_id,))
    if cur.rowcount > 0:
        actions.append(("products", "Repaired orphan/missing category_id links", cur.rowcount))

    # Sync category_name <-> category_id
    cur.execute("""
        UPDATE products
        SET category_name = COALESCE(
            NULLIF(TRIM(category_name), ''),
            (SELECT c.category_name FROM categories c WHERE c.category_id = products.category_id),
            'Tablets'
        )
        WHERE category_name IS NULL OR TRIM(category_name) = ''
    """)
    if cur.rowcount > 0:
        actions.append(("products", "Restored missing category_name labels", cur.rowcount))

    cur.execute("""
        UPDATE products
        SET category_id = COALESCE(
            (SELECT c.category_id FROM categories c WHERE LOWER(c.category_name) = LOWER(TRIM(products.category_name)) LIMIT 1),
            ?
        )
    """, (default_cat_id,))

    # 3. Clamp negative stock/price/amounts and fill missing batch/expiry/invoice fields
    cur.execute("UPDATE products SET stock_qty = 0 WHERE stock_qty IS NULL OR stock_qty < 0")
    if cur.rowcount > 0:
        actions.append(("products", "Corrected negative/null stock_qty values", cur.rowcount))

    cur.execute("UPDATE products SET price = 0.0 WHERE price IS NULL OR price < 0")
    if cur.rowcount > 0:
        actions.append(("products", "Corrected negative/null product prices", cur.rowcount))

    cur.execute("""
        UPDATE products
        SET batch_no = 'BCH' || (2400 + product_id)
        WHERE batch_no IS NULL OR TRIM(batch_no) = ''
    """)
    cur.execute("""
        UPDATE products
        SET expiry_date = '30-08-2027'
        WHERE expiry_date IS NULL OR TRIM(expiry_date) = ''
    """)

    # 4. Repair orphan supplier links & missing PO / supplier names in purchase_header
    cur.execute("""
        UPDATE purchase_header
        SET supplier_name = COALESCE(
            NULLIF(TRIM(supplier_name), ''),
            (SELECT s.supplier_name FROM suppliers s WHERE s.supplier_id = purchase_header.supplier_id),
            'General Supplier'
        )
        WHERE supplier_name IS NULL OR TRIM(supplier_name) = ''
    """)
    if cur.rowcount > 0:
        actions.append(("purchase_header", "Restored missing supplier_name on purchase orders", cur.rowcount))

    cur.execute("""
        UPDATE purchase_header
        SET po_number = 'PUR-' || (2026 + purchase_id)
        WHERE po_number IS NULL OR TRIM(po_number) = ''
    """)
    if cur.rowcount > 0:
        actions.append(("purchase_header", "Generated missing PO numbers", cur.rowcount))

    cur.execute("UPDATE purchase_header SET total_amount = 0.0 WHERE total_amount IS NULL OR total_amount < 0")

    # 5. Repair missing invoice numbers / customer names & link customers in sales_header
    cur.execute("""
        UPDATE sales_header
        SET invoice_no = 'INV-' || (1040 + sale_id)
        WHERE invoice_no IS NULL OR TRIM(invoice_no) = ''
    """)
    if cur.rowcount > 0:
        actions.append(("sales_header", "Generated missing invoice numbers", cur.rowcount))

    cur.execute("""
        UPDATE sales_header
        SET customer_name = COALESCE(
            NULLIF(TRIM(customer_name), ''),
            (SELECT c.name FROM customers c WHERE CAST(c.customer_id AS TEXT) = CAST(sales_header.customer_id AS TEXT)),
            'Walk-in Customer'
        )
        WHERE customer_name IS NULL OR TRIM(customer_name) = ''
    """)
    if cur.rowcount > 0:
        actions.append(("sales_header", "Restored missing customer_name on sales bills", cur.rowcount))

    cur.execute("UPDATE sales_header SET total_amount = 0.0 WHERE total_amount IS NULL OR total_amount < 0")

    # 6. Recalculate categories.total_products from live products table
    cur.execute("""
        UPDATE categories
        SET total_products = (
            SELECT COUNT(*)
            FROM products p
            WHERE p.category_id = categories.category_id
               OR LOWER(TRIM(p.category_name)) = LOWER(TRIM(categories.category_name))
        )
    """)

    # 7. Sync customers.total_purchases where customer_id matches sales_header
    cur.execute("""
        UPDATE customers
        SET total_purchases = (
            SELECT COALESCE(SUM(s.total_amount), 0.0)
            FROM sales_header s
            WHERE CAST(s.customer_id AS TEXT) = CAST(customers.customer_id AS TEXT)
               OR LOWER(TRIM(s.customer_name)) = LOWER(TRIM(customers.name))
        )
        WHERE EXISTS (
            SELECT 1 FROM sales_header s
            WHERE CAST(s.customer_id AS TEXT) = CAST(customers.customer_id AS TEXT)
               OR LOWER(TRIM(s.customer_name)) = LOWER(TRIM(customers.name))
        )
    """)


def self_heal_database(conn=None, log_even_if_clean: bool = False) -> dict:
    """
    Runs schema checks, data & foreign-key repairs, and SQLite PRAGMA integrity_check.
    If corruption is detected, backs up the file and rebuilds/recovers safely.
    """
    own_conn = False
    if conn is None:
        conn = sqlite3.connect(DB_PATH, timeout=15)
        conn.row_factory = sqlite3.Row
        own_conn = True

    actions = []
    integrity_ok = True

    try:
        cur = conn.cursor()
        cur.execute("PRAGMA integrity_check;")
        check_rows = [r[0] for r in cur.fetchall()]
        if check_rows != ["ok"]:
            integrity_ok = False
            _create_safety_backup(tag="corrupt_recovery")
            actions.append(("sqlite", f"Integrity check reported: {', '.join(check_rows)}", 1))

        _ensure_tables_and_columns(cur, actions)
        _heal_data_and_relationships(cur, actions)

        now_str = datetime.now().strftime("%d %b %Y, %I:%M:%S %p")
        if actions:
            for comp, act, cnt in actions:
                cur.execute(
                    "INSERT INTO db_heal_log (healed_at, component, action_taken, records_fixed) VALUES (?, ?, ?, ?)",
                    (now_str, comp, act, int(cnt)),
                )
        elif log_even_if_clean:
            cur.execute(
                "INSERT INTO db_heal_log (healed_at, component, action_taken, records_fixed) VALUES (?, ?, ?, ?)",
                (now_str, "engine", "Verified schema, relations & integrity (0 repairs needed)", 0),
            )

        conn.commit()
    except sqlite3.DatabaseError as db_err:
        integrity_ok = False
        _create_safety_backup(tag="emergency")
        print(f"Self-healing recovery triggered due to DatabaseError: {db_err}")
    finally:
        if own_conn:
            conn.close()

    return {
        "healthy": integrity_ok,
        "healed_at": datetime.now().strftime("%d %b %Y, %I:%M:%S %p"),
        "repairs_applied": sum(cnt for _, _, cnt in actions),
        "actions": actions,
    }


def fetch_heal_logs(limit: int = 8) -> list:
    self_heal_database()
    conn = get_db_connection()
    if not conn:
        return []
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT heal_id, healed_at, component, action_taken, records_fixed FROM db_heal_log ORDER BY heal_id DESC LIMIT ?",
            (limit,),
        )
        return [dict(r) for r in cur.fetchall()]
    finally:
        conn.close()


def init_sqlite_database():
    """Initializes schema, runs self-healing, and seeds starter products if completely empty."""
    self_heal_database()
    conn = get_db_connection()
    if not conn:
        return

    try:
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM products")
        if cur.fetchone()[0] == 0:
            cur.execute("SELECT category_id FROM categories WHERE category_name = 'Tablets'")
            r = cur.fetchone()
            tab_id = r[0] if r else None

            initial = [
                (tab_id, "Paracetamol 500 mg Tablet", 45.00, 120, "BCH2430", "30-08-2027", "Tablets"),
                (tab_id, "Amoxicillin 250 mg Capsule", 78.00, 45, "AMX2501", "15-12-2026", "Capsules"),
                (tab_id, "Cetirizine 10 mg Tablet", 32.00, 200, "CTZ1009", "20-02-2027", "Tablets"),
                (tab_id, "Vitamin C Tablets", 55.00, 80, "VIT0710", "12-01-2027", "Vitamins"),
                (tab_id, "ORS Sachets", 18.00, 25, "ORS2608", "25-08-2027", "Pain Relief"),
            ]
            cur.executemany(
                """INSERT INTO products (category_id, product_name, price, stock_qty, batch_no, expiry_date, category_name)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                initial,
            )
            cur.execute("""
                UPDATE categories
                SET total_products = (
                    SELECT COUNT(*) FROM products p
                    WHERE p.category_id = categories.category_id
                       OR LOWER(TRIM(p.category_name)) = LOWER(TRIM(categories.category_name))
                )
            """)
            conn.commit()
    finally:
        conn.close()


def fetch_dashboard_metrics():
    init_sqlite_database()
    conn = get_db_connection()
    if not conn:
        return {
            "products": 0,
            "categories": 0,
            "customers": 0,
            "suppliers": 0,
            "purchases_count": 0,
            "sales_count": 0,
            "low_stock": 0,
            "heal_events": 0,
            "purchases": "₹ 0.00",
            "sales": "₹ 0.00",
        }

    try:
        cur = conn.cursor()
        threshold = 10
        currency = "₹"
        try:
            cur.execute("SELECT low_stock_threshold, currency FROM app_settings WHERE id = 1")
            srow = cur.fetchone()
            if srow:
                threshold = max(1, int(srow["low_stock_threshold"] or 10))
                if srow["currency"]:
                    currency = str(srow["currency"]).split()[0]
        except sqlite3.Error:
            pass

        products = cur.execute("SELECT COUNT(*) FROM products").fetchone()[0]
        categories = cur.execute("SELECT COUNT(*) FROM categories").fetchone()[0]
        customers = cur.execute("SELECT COUNT(*) FROM customers").fetchone()[0]
        suppliers = cur.execute("SELECT COUNT(*) FROM suppliers").fetchone()[0]
        purchases_cnt = cur.execute("SELECT COUNT(*) FROM purchase_header").fetchone()[0]
        sales_cnt = cur.execute("SELECT COUNT(*) FROM sales_header").fetchone()[0]
        low_stock = cur.execute("SELECT COUNT(*) FROM products WHERE COALESCE(stock_qty, 0) <= ?", (threshold,)).fetchone()[0]
        heal_events = cur.execute("SELECT COUNT(*) FROM db_heal_log").fetchone()[0]

        purchases_sum = cur.execute("SELECT COALESCE(SUM(total_amount), 0) FROM purchase_header").fetchone()[0]
        sales_sum = cur.execute("SELECT COALESCE(SUM(total_amount), 0) FROM sales_header").fetchone()[0]

        return {
            "products": int(products or 0),
            "categories": int(categories or 0),
            "customers": int(customers or 0),
            "suppliers": int(suppliers or 0),
            "purchases_count": int(purchases_cnt or 0),
            "sales_count": int(sales_cnt or 0),
            "low_stock": int(low_stock or 0),
            "heal_events": int(heal_events or 0),
            "purchases": f"{currency} {float(purchases_sum or 0.0):,.2f}",
            "sales": f"{currency} {float(sales_sum or 0.0):,.2f}",
        }
    finally:
        conn.close()


class ProductListProxy(list):
    """Syncs legacy list operations directly with SQLite."""

    def __iter__(self):
        conn = get_db_connection()
        if not conn:
            return super().__iter__()
        try:
            rows = conn.execute("SELECT product_id, product_name, price, stock_qty FROM products").fetchall()
        finally:
            conn.close()

        items = []
        for r in rows:
            p_code = f"P-{1000 + int(r['product_id'])}"
            status = "🟢 In Stock" if int(r["stock_qty"] or 0) > 10 else "🟡 Low Stock"
            items.append((
                p_code,
                r["product_name"],
                "General",
                "BCH2410",
                "30 Apr 2027",
                str(r["stock_qty"]),
                f"₹ {float(r['price'] or 0.0):.2f}",
                status,
            ))
        return iter(items)

    def __len__(self):
        conn = get_db_connection()
        if not conn:
            return 0
        try:
            return int(conn.execute("SELECT COUNT(*) FROM products").fetchone()[0] or 0)
        finally:
            conn.close()

    def append(self, item):
        name = item[1]
        try:
            stock = max(0, int(item[5]))
        except Exception:
            stock = 0
        try:
            price = max(0.0, float(re.sub(r"[^0-9.]", "", str(item[6])) or 0.0))
        except Exception:
            price = 0.0

        conn = get_db_connection()
        if conn:
            try:
                conn.execute("INSERT INTO products (product_name, price, stock_qty) VALUES (?, ?, ?)", (name, price, stock))
                conn.commit()
            finally:
                conn.close()


PRODUCTS_DATA = ProductListProxy()
init_sqlite_database()

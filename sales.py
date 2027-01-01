import os
import sqlite3
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "pharmaflow.db")


def ensure_sales_tables():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        cur = conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS customers (
                customer_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                phone TEXT,
                email TEXT,
                address TEXT,
                status TEXT DEFAULT 'Active',
                total_purchases REAL DEFAULT 0.0
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS products (
                product_id INTEGER PRIMARY KEY AUTOINCREMENT,
                category_id INTEGER,
                product_name TEXT NOT NULL,
                price REAL NOT NULL,
                stock_qty INTEGER DEFAULT 0
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS sales_header (
                sale_id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_id TEXT,
                customer_name TEXT,
                invoice_no TEXT,
                sale_date TEXT NOT NULL,
                total_amount REAL NOT NULL
            )
        """)
        cur.execute("PRAGMA table_info(sales_header)")
        cols = {r["name"] for r in cur.fetchall()}
        if "customer_name" not in cols:
            cur.execute("ALTER TABLE sales_header ADD COLUMN customer_name TEXT")
        if "invoice_no" not in cols:
            cur.execute("ALTER TABLE sales_header ADD COLUMN invoice_no TEXT")

        cur.execute("""
            CREATE TABLE IF NOT EXISTS sales_details (
                sale_detail_id INTEGER PRIMARY KEY AUTOINCREMENT,
                sale_id INTEGER,
                product_id INTEGER,
                product_name TEXT,
                batch_no TEXT,
                quantity INTEGER NOT NULL,
                price REAL NOT NULL,
                FOREIGN KEY (sale_id) REFERENCES sales_header(sale_id) ON DELETE CASCADE
            )
        """)
        cur.execute("PRAGMA table_info(sales_details)")
        dcols = {r["name"] for r in cur.fetchall()}
        if "product_name" not in dcols:
            cur.execute("ALTER TABLE sales_details ADD COLUMN product_name TEXT")
        if "batch_no" not in dcols:
            cur.execute("ALTER TABLE sales_details ADD COLUMN batch_no TEXT")
        conn.commit()
    finally:
        conn.close()


def fetch_customers_list():
    ensure_sales_tables()
    defaults = ["Aarav Sharma", "Neha Gupta", "Rohit Mehta", "Priya Singh", "Manish Kumar", "Walk-in Customer"]
    conn = sqlite3.connect(DB_PATH)
    try:
        cur = conn.cursor()
        cur.execute("SELECT name FROM customers ORDER BY name")
        rows = [r[0] for r in cur.fetchall() if r[0]]
        return rows if rows else defaults
    except sqlite3.Error:
        return defaults
    finally:
        conn.close()


def fetch_products_catalog():
    ensure_sales_tables()
    fallback = [
        {"product_id": 1, "product_name": "Paracetamol 500 mg", "batch_no": "BCH2430", "price": 45.00, "stock_qty": 120},
        {"product_id": 2, "product_name": "Amoxicillin 250 mg", "batch_no": "AMX2501", "price": 78.00, "stock_qty": 45},
        {"product_id": 3, "product_name": "Cetirizine 10 mg", "batch_no": "CTZ1009", "price": 32.00, "stock_qty": 200},
        {"product_id": 4, "product_name": "Vitamin C Tablets", "batch_no": "VIT0710", "price": 60.00, "stock_qty": 80},
        {"product_id": 5, "product_name": "ORS Sachets", "batch_no": "ORS2608", "price": 22.00, "stock_qty": 25},
    ]
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        cur = conn.cursor()
        cur.execute("SELECT product_id, product_name, price, stock_qty FROM products ORDER BY product_name")
        rows = cur.fetchall()
        if not rows:
            return fallback
        out = []
        for idx, r in enumerate(rows, start=1):
            code_prefix = "".join(ch for ch in r["product_name"].upper() if ch.isalpha())[:3] or "MED"
            out.append({
                "product_id": r["product_id"],
                "product_name": r["product_name"],
                "batch_no": f"{code_prefix}{2400 + idx}",
                "price": float(r["price"]),
                "stock_qty": int(r["stock_qty"] or 0),
            })
        return out
    except sqlite3.Error:
        return fallback
    finally:
        conn.close()


def fetch_recent_sales():
    ensure_sales_tables()
    sample_rows = [
        ("INV-1045", "16 Oct 2026", "Aarav Sharma", "₹ 1,250"),
        ("INV-1044", "14 Oct 2026", "Neha Gupta", "₹ 2,800"),
        ("INV-1043", "13 Oct 2026", "Rohit Mehta", "₹ 950"),
        ("INV-1042", "12 Oct 2026", "Priya Singh", "₹ 1,850"),
        ("INV-1041", "11 Oct 2026", "Manish Kumar", "₹ 1,200"),
    ]
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        cur = conn.cursor()
        cur.execute("""
            SELECT COALESCE(invoice_no, 'INV-' || (1040 + sale_id)) AS inv,
                   sale_date,
                   COALESCE(customer_name, 'Aarav Sharma') AS cust,
                   total_amount
            FROM sales_header
            ORDER BY sale_id DESC
            LIMIT 15
        """)
        rows = cur.fetchall()
        if not rows:
            return sample_rows
        return [(r["inv"], r["sale_date"], r["cust"], f"₹ {float(r['total_amount']):,.0f}") for r in rows]
    except sqlite3.Error:
        return sample_rows
    finally:
        conn.close()


class SalesPage(tk.Frame):
    """Exact visual layout for PharmaFlow IMS Sales Management screen."""

    def __init__(self, parent, on_navigate=None, on_logout=None, embedded=False):
        super().__init__(parent, bg="#f4f7fb")
        self.on_navigate = on_navigate
        self.on_logout = on_logout
        self.embedded = embedded

        self.customers = fetch_customers_list()
        self.catalog = fetch_products_catalog()

        self.v_customer = tk.StringVar(value=self.customers[0] if self.customers else "Aarav Sharma")
        self.v_search = tk.StringVar()
        self.v_total_amt = tk.StringVar(value="Total Amount: ₹ 168.00")

        # Default 2 bill rows matching screenshot
        self.bill_items = [
            {"product_id": 1, "product_name": "Paracetamol 500 mg", "batch_no": "BCH2430", "qty": 2, "price": 45.00},
            {"product_id": 2, "product_name": "Amoxicillin 250 mg", "batch_no": "AMX2501", "qty": 1, "price": 78.00},
        ]

        self._page_num = 1
        self._items_container = None
        self._recent_container = None
        self._kpi_labels = {}

        self._build_ui()
        self._render_bill_rows()
        self._render_recent_sales()

    def _build_ui(self):
        if not self.embedded:
            top_bar = tk.Frame(self, bg="#ffffff", height=54, highlightthickness=1, highlightbackground="#e2e8f0")
            top_bar.pack(fill="x", side="top")
            top_bar.pack_propagate(False)

            right_hdr = tk.Frame(top_bar, bg="#ffffff")
            right_hdr.pack(side="right", padx=22)

            tk.Label(right_hdr, text="📅  16 Oct 2026", font=("Segoe UI", 9, "bold"), bg="#ffffff", fg="#334155").pack(side="left", padx=12)
            tk.Label(right_hdr, text="|", font=("Segoe UI", 10), bg="#ffffff", fg="#cbd5e1").pack(side="left", padx=4)
            tk.Label(right_hdr, text="👤  Admin ▾", font=("Segoe UI", 9, "bold"), bg="#ffffff", fg="#1e293b").pack(side="left", padx=12)
            tk.Label(right_hdr, text="|", font=("Segoe UI", 10), bg="#ffffff", fg="#cbd5e1").pack(side="left", padx=4)

            tk.Button(
                right_hdr,
                text="↪  Logout",
                font=("Segoe UI", 9, "bold"),
                bg="#ffffff",
                fg="#1e293b",
                bd=0,
                activebackground="#f1f5f9",
                cursor="hand2",
                command=self._handle_logout,
            ).pack(side="left", padx=8)

        body = tk.Frame(self, bg="#f4f7fb")
        body.pack(fill="both", expand=True)

        if not self.embedded:
            self._build_left_sidebar(body)

        pad_x = 18 if self.embedded else 22
        pad_y = 14 if self.embedded else 16
        main_area = tk.Frame(body, bg="#f4f7fb")
        main_area.pack(side="left", fill="both", expand=True, padx=pad_x, pady=pad_y)

        self._build_header_banner(main_area)
        self._build_kpi_row(main_area)
        self._build_main_cards(main_area)

    def _build_left_sidebar(self, parent):
        sidebar = tk.Frame(parent, bg="#081c3a", width=215)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        brand = tk.Frame(sidebar, bg="#081c3a")
        brand.pack(fill="x", padx=18, pady=(18, 16))

        pill = tk.Canvas(brand, width=34, height=34, bg="#081c3a", highlightthickness=0)
        pill.pack(side="left", padx=(0, 10))
        pill.create_oval(3, 3, 31, 31, fill="#0ea5e9", outline="#38bdf8", width=2)
        pill.create_text(17, 17, text="💊", font=("Segoe UI", 13))

        b_txt = tk.Frame(brand, bg="#081c3a")
        b_txt.pack(side="left")
        tk.Label(b_txt, text="PharmaFlow IMS", font=("Segoe UI", 12, "bold"), bg="#081c3a", fg="#ffffff").pack(anchor="w")
        tk.Label(b_txt, text="Inventory & Operations", font=("Segoe UI", 8), bg="#081c3a", fg="#94a3b8").pack(anchor="w")

        modules = [
            ("🏠", "Dashboard"),
            ("📦", "Products"),
            ("🏷️", "Categories"),
            ("👥", "Customers"),
            ("🚚", "Suppliers"),
            ("📄", "Purchases"),
            ("🛒", "Sales"),
            ("📦", "Stock"),
            ("📊", "Reports"),
            ("⚙️", "Settings"),
        ]

        for icon, label in modules:
            is_active = label == "Sales"
            btn = tk.Button(
                sidebar,
                text=f"  {icon}   {label}",
                font=("Segoe UI", 10, "bold" if is_active else "normal"),
                bg="#0a84ff" if is_active else "#081c3a",
                fg="#ffffff" if is_active else "#cbd5e1",
                activebackground="#122e59",
                activeforeground="#ffffff",
                anchor="w",
                bd=0,
                padx=18,
                pady=9,
                cursor="hand2",
                command=lambda m=label: self._nav_module(m),
            )
            btn.pack(fill="x", pady=1)

        footer = tk.Frame(sidebar, bg="#081c3a")
        footer.pack(side="bottom", fill="x", padx=18, pady=18)
        tk.Label(footer, text="💊  Better Inventory", font=("Segoe UI", 9, "bold"), bg="#081c3a", fg="#ffffff").pack(anchor="w")
        tk.Label(footer, text="     Healthier Tomorrow", font=("Segoe UI", 9, "bold"), bg="#081c3a", fg="#ffffff").pack(anchor="w")
        tk.Frame(footer, bg="#14b8a6", height=3, width=48).pack(anchor="w", pady=(6, 0))

    def _build_header_banner(self, parent):
        banner = tk.Frame(parent, bg="#f4f7fb")
        banner.pack(fill="x", pady=(0, 12))

        left = tk.Frame(banner, bg="#f4f7fb")
        left.pack(side="left")

        icon_box = tk.Frame(left, bg="#e0ecff", width=44, height=44, highlightthickness=1, highlightbackground="#bfdbfe")
        icon_box.pack(side="left", padx=(0, 12))
        icon_box.pack_propagate(False)
        tk.Label(icon_box, text="🛒", font=("Segoe UI", 17), bg="#e0ecff", fg="#1d6fe8").place(relx=0.5, rely=0.5, anchor="center")

        title_col = tk.Frame(left, bg="#f4f7fb")
        title_col.pack(side="left")
        tk.Label(title_col, text="Sales Management", font=("Segoe UI", 17, "bold"), bg="#f4f7fb", fg="#0f172a").pack(anchor="w")
        tk.Label(title_col, text="Create and manage sales bills", font=("Segoe UI", 9), bg="#f4f7fb", fg="#64748b").pack(anchor="w")

        tk.Button(
            banner,
            text="+  New Sale",
            font=("Segoe UI", 9, "bold"),
            bg="#1d6fe8",
            fg="#ffffff",
            activebackground="#155ec7",
            activeforeground="#ffffff",
            bd=0,
            padx=16,
            pady=8,
            cursor="hand2",
            command=self._reset_bill,
        ).pack(side="right")

    def _build_kpi_row(self, parent):
        row = tk.Frame(parent, bg="#f4f7fb")
        row.pack(fill="x", pady=(0, 12))
        for i in range(3):
            row.columnconfigure(i, weight=1, uniform="skpi")

        specs = [
            ("total_sales", "Total Sales", "₹ 45,250", "↑ +12%", "🛒", "#dcfce7", "#16a34a", "#f0fdf4", "#bbf7d0"),
            ("today_sales", "Today's Sales", "₹ 2,850", "↑ +8%", "📅", "#dbeafe", "#1d6fe8", "#eff6ff", "#bfdbfe"),
            ("total_inv", "Total Invoices", "124", "↑ +10%", "🧾", "#ede9fe", "#7c3aed", "#f5f3ff", "#ddd6fe"),
        ]

        for idx, (key, title, val, delta, icon, ibg, ifg, cbg, border_c) in enumerate(specs):
            card = tk.Frame(row, bg=cbg, highlightthickness=1, highlightbackground=border_c, padx=16, pady=12)
            card.grid(row=0, column=idx, sticky="nsew", padx=(0 if idx == 0 else 7, 0 if idx == 2 else 7))

            top = tk.Frame(card, bg=cbg)
            top.pack(fill="x")

            ib = tk.Frame(top, bg=ibg, width=38, height=38)
            ib.pack(side="left", padx=(0, 12))
            ib.pack_propagate(False)
            tk.Label(ib, text=icon, font=("Segoe UI", 15), bg=ibg, fg=ifg).place(relx=0.5, rely=0.5, anchor="center")

            mid = tk.Frame(top, bg=cbg)
            mid.pack(side="left", fill="x", expand=True)
            tk.Label(mid, text=title, font=("Segoe UI", 9, "bold"), bg=cbg, fg="#334155").pack(anchor="w")
            lbl_v = tk.Label(mid, text=val, font=("Segoe UI", 16, "bold"), bg=cbg, fg="#0f172a")
            lbl_v.pack(anchor="w")

            bars = tk.Canvas(top, width=38, height=30, bg=cbg, highlightthickness=0)
            bars.pack(side="right", anchor="s")
            for bi, bh in enumerate([9, 13, 18, 22, 27]):
                x0 = bi * 7 + 2
                bars.create_rectangle(x0, 28 - bh, x0 + 5, 28, fill=ifg, outline="")

            tk.Label(card, text=delta, font=("Segoe UI", 8, "bold"), bg=cbg, fg="#15803d").pack(anchor="w", padx=(50, 0), pady=(2, 0))
            self._kpi_labels[key] = lbl_v

    def _build_main_cards(self, parent):
        split = tk.Frame(parent, bg="#f4f7fb")
        split.pack(fill="both", expand=True)
        split.columnconfigure(0, weight=5, uniform="scol")
        split.columnconfigure(1, weight=4, uniform="scol")
        split.rowconfigure(0, weight=1)

        # Left Card: Create Sales Bill
        left_card = tk.Frame(split, bg="#ffffff", highlightthickness=1, highlightbackground="#e2e8f0", padx=16, pady=14)
        left_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        tk.Label(left_card, text="Create Sales Bill", font=("Segoe UI", 12, "bold"), bg="#ffffff", fg="#0f172a").pack(anchor="w", pady=(0, 10))

        # Customer Selector Row
        cust_row = tk.Frame(left_card, bg="#ffffff")
        cust_row.pack(fill="x", pady=(0, 8))
        tk.Label(cust_row, text="Customer", font=("Segoe UI", 9, "bold"), bg="#ffffff", fg="#334155", width=11, anchor="w").pack(side="left")

        cb_cust = ttk.Combobox(cust_row, textvariable=self.v_customer, values=self.customers, font=("Segoe UI", 9))
        cb_cust.pack(side="left", fill="x", expand=True, ipady=3)

        tk.Button(
            cust_row,
            text="+",
            font=("Segoe UI", 10, "bold"),
            bg="#eff6ff",
            fg="#1d6fe8",
            highlightthickness=1,
            highlightbackground="#bfdbfe",
            bd=0,
            width=3,
            cursor="hand2",
            command=self._quick_add_customer,
        ).pack(side="left", padx=(6, 0), ipady=1)

        # Search Product Box
        search_wrap = tk.Frame(left_card, bg="#f8fafc", highlightthickness=1, highlightbackground="#cbd5e1")
        search_wrap.pack(fill="x", pady=(0, 10))
        ent_search = tk.Entry(search_wrap, textvariable=self.v_search, font=("Segoe UI", 9), bg="#f8fafc", fg="#334155", bd=0)
        ent_search.pack(side="left", fill="x", expand=True, padx=10, pady=6)
        ent_search.insert(0, "Search Product...")
        ent_search.bind("<FocusIn>", lambda e: ent_search.get() == "Search Product..." and ent_search.delete(0, "end"))
        ent_search.bind("<Return>", lambda e: self._add_product_dialog(ent_search.get()))

        tk.Button(
            search_wrap,
            text="🔍",
            font=("Segoe UI", 9),
            bg="#f8fafc",
            fg="#64748b",
            bd=0,
            cursor="hand2",
            command=lambda: self._add_product_dialog(ent_search.get()),
        ).pack(side="right", padx=8)

        # Bill Items Table Header
        tbl_hdr = tk.Frame(left_card, bg="#f8fafc", pady=6)
        tbl_hdr.pack(fill="x")
        cols = [("Product", 22), ("Batch No.", 11), ("Qty", 8), ("Price (₹)", 10), ("Total (₹)", 10), ("", 4)]
        for title, w in cols:
            tk.Label(tbl_hdr, text=title, font=("Segoe UI", 8, "bold"), bg="#f8fafc", fg="#475569", width=w, anchor="w").pack(side="left", padx=2)

        self._items_container = tk.Frame(left_card, bg="#ffffff")
        self._items_container.pack(fill="both", expand=True)

        # Add Product + Total Amount Row
        mid_bar = tk.Frame(left_card, bg="#ffffff")
        mid_bar.pack(fill="x", pady=(10, 8))

        tk.Button(
            mid_bar,
            text="+ Add Product",
            font=("Segoe UI", 9, "bold"),
            bg="#1d6fe8",
            fg="#ffffff",
            bd=0,
            padx=12,
            pady=6,
            cursor="hand2",
            command=self._add_product_dialog,
        ).pack(side="left")

        tk.Label(mid_bar, textvariable=self.v_total_amt, font=("Segoe UI", 11, "bold"), bg="#ffffff", fg="#1d6fe8").pack(side="right")

        tk.Frame(left_card, bg="#e2e8f0", height=1).pack(fill="x", pady=(4, 10))

        # Bottom Actions: Cancel | Generate Bill
        act_bar = tk.Frame(left_card, bg="#ffffff")
        act_bar.pack(fill="x")

        tk.Button(
            act_bar,
            text="🖨  Generate Bill",
            font=("Segoe UI", 9, "bold"),
            bg="#1d6fe8",
            fg="#ffffff",
            bd=0,
            padx=16,
            pady=7,
            cursor="hand2",
            command=self._generate_bill,
        ).pack(side="right", padx=(8, 0))

        tk.Button(
            act_bar,
            text="Cancel",
            font=("Segoe UI", 9, "bold"),
            bg="#f8fafc",
            fg="#334155",
            highlightthickness=1,
            highlightbackground="#cbd5e1",
            bd=0,
            padx=14,
            pady=6,
            cursor="hand2",
            command=self._reset_bill,
        ).pack(side="right")

        # Right Card: Recent Sales
        right_card = tk.Frame(split, bg="#ffffff", highlightthickness=1, highlightbackground="#e2e8f0", padx=16, pady=14)
        right_card.grid(row=0, column=1, sticky="nsew", padx=(8, 0))

        r_hdr = tk.Frame(right_card, bg="#ffffff")
        r_hdr.pack(fill="x", pady=(0, 10))
        tk.Label(r_hdr, text="Recent Sales", font=("Segoe UI", 12, "bold"), bg="#ffffff", fg="#0f172a").pack(side="left")
        tk.Button(
            r_hdr,
            text="View All →",
            font=("Segoe UI", 9, "bold"),
            bg="#ffffff",
            fg="#1d6fe8",
            bd=0,
            cursor="hand2",
            command=lambda: self._nav_module("Reports"),
        ).pack(side="right")

        rt_hdr = tk.Frame(right_card, bg="#f8fafc", pady=6)
        rt_hdr.pack(fill="x")
        for title, w in [("Invoice No.", 11), ("Date", 12), ("Customer", 15), ("Total", 9), ("Action", 6)]:
            tk.Label(rt_hdr, text=title, font=("Segoe UI", 8, "bold"), bg="#f8fafc", fg="#475569", width=w, anchor="w").pack(side="left", padx=2)

        self._recent_container = tk.Frame(right_card, bg="#ffffff")
        self._recent_container.pack(fill="both", expand=True)

        # Pagination Footer (< 1 2 3 >)
        pag = tk.Frame(right_card, bg="#ffffff")
        pag.pack(fill="x", pady=(8, 0))
        pag_inner = tk.Frame(pag, bg="#ffffff")
        pag_inner.pack(side="right")

        for lbl in ["<", "1", "2", "3", ">"]:
            is_cur = lbl == str(self._page_num)
            tk.Button(
                pag_inner,
                text=lbl,
                font=("Segoe UI", 8, "bold"),
                bg="#1d6fe8" if is_cur else "#f1f5f9",
                fg="#ffffff" if is_cur else "#475569",
                bd=0,
                width=3,
                pady=3,
                cursor="hand2",
                command=lambda p=lbl: self._change_page(p),
            ).pack(side="left", padx=2)

    def _render_bill_rows(self):
        for w in self._items_container.winfo_children():
            w.destroy()

        total = 0.0
        for idx, item in enumerate(self.bill_items):
            line_total = float(item["qty"]) * float(item["price"])
            total += line_total

            row = tk.Frame(self._items_container, bg="#ffffff", pady=6)
            row.pack(fill="x")
            tk.Frame(self._items_container, bg="#f1f5f9", height=1).pack(fill="x")

            tk.Label(row, text=item["product_name"], font=("Segoe UI", 9), bg="#ffffff", fg="#1e293b", width=22, anchor="w").pack(side="left", padx=2)
            tk.Label(row, text=item["batch_no"], font=("Segoe UI", 8), bg="#ffffff", fg="#64748b", width=11, anchor="w").pack(side="left", padx=2)

            qty_var = tk.StringVar(value=str(item["qty"]))
            sb = ttk.Spinbox(
                row,
                from_=1,
                to=500,
                textvariable=qty_var,
                width=4,
                font=("Segoe UI", 9),
                command=lambda i=idx, v=qty_var: self._update_qty(i, v.get()),
            )
            sb.pack(side="left", padx=(2, 14))
            sb.bind("<KeyRelease>", lambda e, i=idx, v=qty_var: self._update_qty(i, v.get()))

            tk.Label(row, text=f"{item['price']:.2f}", font=("Segoe UI", 9), bg="#ffffff", fg="#334155", width=10, anchor="w").pack(side="left", padx=2)
            tk.Label(row, text=f"{line_total:.2f}", font=("Segoe UI", 9, "bold"), bg="#ffffff", fg="#0f172a", width=10, anchor="w").pack(side="left", padx=2)

            tk.Button(
                row,
                text="🗑",
                font=("Segoe UI", 9),
                bg="#fee2e2",
                fg="#ef4444",
                bd=0,
                padx=5,
                pady=1,
                cursor="hand2",
                command=lambda i=idx: self._remove_item(i),
            ).pack(side="right", padx=2)

        self.v_total_amt.set(f"Total Amount: ₹ {total:,.2f}")

    def _update_qty(self, idx, raw_val):
        try:
            q = max(1, int(raw_val))
            self.bill_items[idx]["qty"] = q
            total = sum(it["qty"] * it["price"] for it in self.bill_items)
            self.v_total_amt.set(f"Total Amount: ₹ {total:,.2f}")
        except (ValueError, IndexError):
            pass

    def _remove_item(self, idx):
        if 0 <= idx < len(self.bill_items):
            self.bill_items.pop(idx)
            self._render_bill_rows()

    def _add_product_dialog(self, query=""):
        dlg = tk.Toplevel(self)
        dlg.title("Add Medicine to Bill")
        dlg.geometry("420x250")
        dlg.configure(bg="#ffffff")
        dlg.transient(self.winfo_toplevel())
        dlg.grab_set()

        tk.Label(dlg, text="Select Medicine", font=("Segoe UI", 11, "bold"), bg="#ffffff", fg="#0f172a").pack(anchor="w", padx=18, pady=(14, 8))

        names = [f"{p['product_name']}  (₹{p['price']:.2f} | Stock: {p['stock_qty']})" for p in self.catalog]
        sel_var = tk.StringVar(value=names[0] if names else "")
        if query and query != "Search Product...":
            for n in names:
                if query.lower() in n.lower():
                    sel_var.set(n)
                    break

        cb = ttk.Combobox(dlg, textvariable=sel_var, values=names, state="readonly", font=("Segoe UI", 9))
        cb.pack(fill="x", padx=18, pady=6, ipady=3)

        q_row = tk.Frame(dlg, bg="#ffffff")
        q_row.pack(fill="x", padx=18, pady=8)
        tk.Label(q_row, text="Quantity:", font=("Segoe UI", 9, "bold"), bg="#ffffff", fg="#334155").pack(side="left")
        q_var = tk.StringVar(value="1")
        ttk.Spinbox(q_row, from_=1, to=200, textvariable=q_var, width=8).pack(side="left", padx=10)

        def confirm():
            idx = cb.current()
            if idx < 0:
                return
            prod = self.catalog[idx]
            try:
                qty = max(1, int(q_var.get()))
            except ValueError:
                qty = 1
            self.bill_items.append({
                "product_id": prod["product_id"],
                "product_name": prod["product_name"],
                "batch_no": prod["batch_no"],
                "qty": qty,
                "price": prod["price"],
            })
            self._render_bill_rows()
            dlg.destroy()

        tk.Button(
            dlg,
            text="+ Add to Bill",
            font=("Segoe UI", 9, "bold"),
            bg="#1d6fe8",
            fg="#ffffff",
            bd=0,
            padx=16,
            pady=7,
            cursor="hand2",
            command=confirm,
        ).pack(anchor="e", padx=18, pady=(14, 0))

    def _quick_add_customer(self):
        dlg = tk.Toplevel(self)
        dlg.title("Quick Add Customer")
        dlg.geometry("340x180")
        dlg.configure(bg="#ffffff")
        dlg.transient(self.winfo_toplevel())
        dlg.grab_set()

        tk.Label(dlg, text="Customer Name", font=("Segoe UI", 10, "bold"), bg="#ffffff", fg="#0f172a").pack(anchor="w", padx=16, pady=(16, 6))
        name_var = tk.StringVar()
        ttk.Entry(dlg, textvariable=name_var, font=("Segoe UI", 9)).pack(fill="x", padx=16, ipady=3)

        def save_c():
            nm = name_var.get().strip()
            if not nm:
                return
            if nm not in self.customers:
                self.customers.insert(0, nm)
            self.v_customer.set(nm)
            dlg.destroy()

        tk.Button(dlg, text="Save Customer", font=("Segoe UI", 9, "bold"), bg="#1d6fe8", fg="#ffffff", bd=0, padx=14, pady=6, command=save_c).pack(anchor="e", padx=16, pady=16)

    def _generate_bill(self):
        if not self.bill_items:
            messagebox.showwarning("Empty Bill", "Please add at least one product before generating a bill.", parent=self)
            return

        cust = self.v_customer.get().strip() or "Walk-in Customer"
        total = sum(it["qty"] * it["price"] for it in self.bill_items)
        today_str = datetime.now().strftime("%d %b %Y")

        ensure_sales_tables()
        conn = sqlite3.connect(DB_PATH)
        try:
            cur = conn.cursor()
            cur.execute("SELECT COUNT(*) FROM sales_header")
            next_num = 1046 + int(cur.fetchone()[0])
            inv_no = f"INV-{next_num}"

            cur.execute(
                "INSERT INTO sales_header (customer_name, invoice_no, sale_date, total_amount) VALUES (?, ?, ?, ?)",
                (cust, inv_no, today_str, total),
            )
            sale_id = cur.lastrowid

            for it in self.bill_items:
                cur.execute(
                    """INSERT INTO sales_details (sale_id, product_id, product_name, batch_no, quantity, price)
                       VALUES (?, ?, ?, ?, ?, ?)""",
                    (sale_id, it["product_id"], it["product_name"], it["batch_no"], it["qty"], it["price"]),
                )
                cur.execute(
                    "UPDATE products SET stock_qty = MAX(0, stock_qty - ?) WHERE product_id = ?",
                    (it["qty"], it["product_id"]),
                )
            conn.commit()
        finally:
            conn.close()

        self._render_recent_sales()
        messagebox.showinfo("Bill Generated", f"Invoice {inv_no} created for {cust}\nTotal Amount: ₹ {total:,.2f}", parent=self)

    def _reset_bill(self):
        self.bill_items = []
        self._render_bill_rows()

    def _render_recent_sales(self):
        for w in self._recent_container.winfo_children():
            w.destroy()

        rows = fetch_recent_sales()
        for inv, dt, cust, tot in rows[:5]:
            r = tk.Frame(self._recent_container, bg="#ffffff", pady=6)
            r.pack(fill="x")
            tk.Frame(self._recent_container, bg="#f1f5f9", height=1).pack(fill="x")

            tk.Label(r, text=inv, font=("Segoe UI", 8, "bold"), bg="#ffffff", fg="#1e293b", width=11, anchor="w").pack(side="left", padx=2)
            tk.Label(r, text=dt, font=("Segoe UI", 8), bg="#ffffff", fg="#475569", width=12, anchor="w").pack(side="left", padx=2)
            tk.Label(r, text=cust, font=("Segoe UI", 8), bg="#ffffff", fg="#1e293b", width=15, anchor="w").pack(side="left", padx=2)
            tk.Label(r, text=tot, font=("Segoe UI", 8, "bold"), bg="#ffffff", fg="#0f172a", width=9, anchor="w").pack(side="left", padx=2)

            tk.Button(
                r,
                text="👁",
                font=("Segoe UI", 8),
                bg="#eff6ff",
                fg="#1d6fe8",
                bd=0,
                padx=6,
                pady=1,
                cursor="hand2",
                command=lambda info=(inv, dt, cust, tot): messagebox.showinfo("Invoice Summary", f"Invoice: {info[0]}\nDate: {info[1]}\nCustomer: {info[2]}\nTotal: {info[3]}", parent=self),
            ).pack(side="right", padx=2)

    def _change_page(self, p):
        if p in ("1", "2", "3"):
            self._page_num = int(p)
        elif p == "<" and self._page_num > 1:
            self._page_num -= 1
        elif p == ">" and self._page_num < 3:
            self._page_num += 1
        self._render_recent_sales()

    def _nav_module(self, mod_name):
        if callable(self.on_navigate):
            self.on_navigate(mod_name)
        else:
            messagebox.showinfo("Navigation", f"Selected module: {mod_name}", parent=self)

    def _handle_logout(self):
        if callable(self.on_logout):
            self.on_logout()
        else:
            if messagebox.askyesno("Logout", "Are you sure you want to logout?", parent=self):
                self.winfo_toplevel().destroy()


def render_sales_module(viewport, card_bg="#ffffff", text_muted="#64748b", theme=None, on_navigate=None, on_logout=None):
    for w in viewport.winfo_children():
        w.destroy()
    page = SalesPage(viewport, on_navigate=on_navigate, on_logout=on_logout, embedded=True)
    page.pack(fill="both", expand=True)
    return page


if __name__ == "__main__":
    root = tk.Tk()
    root.title("PharmaFlow IMS - Sales Management")
    root.geometry("1380x820")
    root.minsize(1100, 680)
    app = SalesPage(root, embedded=False)
    app.pack(fill="both", expand=True)
    root.mainloop()

import os
import sqlite3
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "pharmaflow.db")


def ensure_purchase_tables():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        cur = conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS suppliers (
                supplier_id INTEGER PRIMARY KEY AUTOINCREMENT,
                supplier_name TEXT NOT NULL,
                phone TEXT,
                address TEXT,
                status TEXT DEFAULT 'Active',
                rating REAL DEFAULT 5.0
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
            CREATE TABLE IF NOT EXISTS purchase_header (
                purchase_id INTEGER PRIMARY KEY AUTOINCREMENT,
                supplier_id INTEGER,
                purchase_date TEXT NOT NULL,
                total_amount REAL NOT NULL,
                status TEXT DEFAULT 'Received',
                po_number TEXT,
                supplier_name TEXT,
                supplier_address TEXT
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS purchase_items (
                item_id INTEGER PRIMARY KEY AUTOINCREMENT,
                purchase_id INTEGER,
                product_name TEXT,
                batch_code TEXT,
                quantity INTEGER,
                rate REAL,
                amount REAL,
                FOREIGN KEY (purchase_id) REFERENCES purchase_header(purchase_id) ON DELETE CASCADE
            )
        """)
        conn.commit()
    finally:
        conn.close()


def fetch_suppliers_list():
    ensure_purchase_tables()
    defaults = ["MedPlus Distributors", "LifeCare Pharma", "HealthPlus", "PharmaHub", "Apex Medico"]
    conn = sqlite3.connect(DB_PATH)
    try:
        cur = conn.cursor()
        cur.execute("SELECT supplier_name FROM suppliers ORDER BY supplier_name")
        rows = [r[0] for r in cur.fetchall() if r[0]]
        return rows if rows else defaults
    except sqlite3.Error:
        return defaults
    finally:
        conn.close()


def fetch_purchase_history():
    ensure_purchase_tables()
    sample_rows = [
        ("PUR-2031", "15 Oct 2026", "MedPlus", "₹ 8,500"),
        ("PUR-2030", "13 Oct 2026", "LifeCare", "₹ 6,200"),
        ("PUR-2029", "10 Oct 2026", "HealthPlus", "₹ 5,800"),
        ("PUR-2028", "08 Oct 2026", "PharmaHub", "₹ 7,200"),
        ("PUR-2027", "05 Oct 2026", "MedPlus", "₹ 4,750"),
    ]
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        cur = conn.cursor()
        cur.execute("""
            SELECT COALESCE(po_number, 'PUR-' || (2026 + purchase_id)) AS po,
                   purchase_date,
                   COALESCE(supplier_name, 'MedPlus') AS sup,
                   total_amount
            FROM purchase_header
            ORDER BY purchase_id DESC
            LIMIT 15
        """)
        rows = cur.fetchall()
        if not rows:
            return sample_rows
        return [(r["po"], r["purchase_date"], r["sup"], f"₹ {float(r['total_amount']):,.0f}") for r in rows]
    except sqlite3.Error:
        return sample_rows
    finally:
        conn.close()


class PurchasesPage(tk.Frame):
    """Exact visual layout for PharmaFlow IMS Purchase Management screen."""

    PRODUCT_CHOICES = [
        ("Amoxicillin 250 mg", "AMX2601", 100, 60.00),
        ("Cetirizine 10 mg", "CTZ1009", 50, 32.00),
        ("Paracetamol 500 mg", "BCH2430", 120, 35.00),
        ("Vitamin C Tablets", "VIT0710", 80, 48.00),
        ("ORS Sachets", "ORS2608", 150, 18.00),
    ]

    def __init__(self, parent, on_navigate=None, on_logout=None, embedded=False):
        super().__init__(parent, bg="#f4f7fb")
        self.on_navigate = on_navigate
        self.on_logout = on_logout
        self.embedded = embedded

        self.suppliers = fetch_suppliers_list()
        self.v_supplier = tk.StringVar(value=self.suppliers[0] if self.suppliers else "MedPlus Distributors")
        self.v_invoice_no = tk.StringVar(value="PUR-2032")
        self.v_purchase_date = tk.StringVar(value="16/10/2026")
        self.v_total_amt = tk.StringVar(value="Total Amount: ₹ 7,600.00")

        self.po_items = [
            {"product_name": "Amoxicillin 250 mg", "batch_code": "AMX2601", "qty": 100, "cost": 60.00},
            {"product_name": "Cetirizine 10 mg", "batch_code": "CTZ1009", "qty": 50, "cost": 32.00},
        ]

        self._page_num = 1
        self._items_container = None
        self._history_container = None
        self._kpi_labels = {}

        self._build_ui()
        self._render_po_rows()
        self._render_purchase_history()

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
            is_active = label == "Purchases"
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
        tk.Label(icon_box, text="📥", font=("Segoe UI", 17), bg="#e0ecff", fg="#1d6fe8").place(relx=0.5, rely=0.5, anchor="center")

        title_col = tk.Frame(left, bg="#f4f7fb")
        title_col.pack(side="left")
        tk.Label(title_col, text="Purchase Management", font=("Segoe UI", 17, "bold"), bg="#f4f7fb", fg="#0f172a").pack(anchor="w")
        tk.Label(title_col, text="Manage purchase orders and invoices", font=("Segoe UI", 9), bg="#f4f7fb", fg="#64748b").pack(anchor="w")

        tk.Button(
            banner,
            text="+  New Purchase",
            font=("Segoe UI", 9, "bold"),
            bg="#1d6fe8",
            fg="#ffffff",
            activebackground="#155ec7",
            activeforeground="#ffffff",
            bd=0,
            padx=16,
            pady=8,
            cursor="hand2",
            command=self._new_purchase_form,
        ).pack(side="right")

    def _build_kpi_row(self, parent):
        row = tk.Frame(parent, bg="#f4f7fb")
        row.pack(fill="x", pady=(0, 12))
        for i in range(3):
            row.columnconfigure(i, weight=1, uniform="pkpi")

        specs = [
            ("total_pur", "Total Purchases", "₹ 32,400", "↑ +8%", "📋", "#dcfce7", "#16a34a", "#f0fdf4", "#bbf7d0"),
            ("today_pur", "Today's Purchase", "₹ 6,200", "↑ +5%", "🛒", "#dbeafe", "#1d6fe8", "#eff6ff", "#bfdbfe"),
            ("total_inv", "Total Invoices", "78", "↑ +7%", "🧾", "#ede9fe", "#7c3aed", "#f5f3ff", "#ddd6fe"),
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
        split.columnconfigure(0, weight=5, uniform="pcol")
        split.columnconfigure(1, weight=4, uniform="pcol")
        split.rowconfigure(0, weight=1)

        # Left Card: Create Purchase Order
        left_card = tk.Frame(split, bg="#ffffff", highlightthickness=1, highlightbackground="#e2e8f0", padx=16, pady=14)
        left_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        tk.Label(left_card, text="Create Purchase Order", font=("Segoe UI", 12, "bold"), bg="#ffffff", fg="#0f172a").pack(anchor="w", pady=(0, 10))

        # Supplier Row
        sup_row = tk.Frame(left_card, bg="#ffffff")
        sup_row.pack(fill="x", pady=(0, 7))
        tk.Label(sup_row, text="Supplier", font=("Segoe UI", 9, "bold"), bg="#ffffff", fg="#334155", width=14, anchor="w").pack(side="left")
        ttk.Combobox(sup_row, textvariable=self.v_supplier, values=self.suppliers, font=("Segoe UI", 9)).pack(side="left", fill="x", expand=True, ipady=2)
        tk.Button(
            sup_row,
            text="+",
            font=("Segoe UI", 10, "bold"),
            bg="#eff6ff",
            fg="#1d6fe8",
            highlightthickness=1,
            highlightbackground="#bfdbfe",
            bd=0,
            width=3,
            cursor="hand2",
            command=self._quick_add_supplier,
        ).pack(side="left", padx=(6, 0), ipady=1)

        # Invoice No Row
        inv_row = tk.Frame(left_card, bg="#ffffff")
        inv_row.pack(fill="x", pady=(0, 7))
        tk.Label(inv_row, text="Invoice No:", font=("Segoe UI", 9, "bold"), bg="#ffffff", fg="#334155", width=14, anchor="w").pack(side="left")
        ttk.Entry(inv_row, textvariable=self.v_invoice_no, font=("Segoe UI", 9)).pack(side="left", fill="x", expand=True, ipady=2)

        # Purchase Date Row
        dt_row = tk.Frame(left_card, bg="#ffffff")
        dt_row.pack(fill="x", pady=(0, 10))
        tk.Label(dt_row, text="Purchase Date", font=("Segoe UI", 9, "bold"), bg="#ffffff", fg="#334155", width=14, anchor="w").pack(side="left")
        dt_wrap = tk.Frame(dt_row, bg="#ffffff", highlightthickness=1, highlightbackground="#cbd5e1")
        dt_wrap.pack(side="left", fill="x", expand=True)
        tk.Entry(dt_wrap, textvariable=self.v_purchase_date, font=("Segoe UI", 9), bg="#ffffff", bd=0).pack(side="left", fill="x", expand=True, padx=8, pady=4)
        tk.Label(dt_wrap, text="📅", font=("Segoe UI", 9), bg="#ffffff", fg="#64748b", padx=6).pack(side="right")

        # PO Items Header
        tbl_hdr = tk.Frame(left_card, bg="#f8fafc", pady=6)
        tbl_hdr.pack(fill="x")
        for title, w in [("Product", 21), ("Batch No.", 11), ("Qty", 8), ("Cost (₹)", 10), ("Total (₹)", 11)]:
            tk.Label(tbl_hdr, text=title, font=("Segoe UI", 8, "bold"), bg="#f8fafc", fg="#475569", width=w, anchor="w").pack(side="left", padx=2)

        self._items_container = tk.Frame(left_card, bg="#ffffff")
        self._items_container.pack(fill="both", expand=True)

        # Total Amount Row
        tot_bar = tk.Frame(left_card, bg="#ffffff")
        tot_bar.pack(fill="x", pady=(8, 8))
        tk.Button(
            tot_bar,
            text="+ Add Item",
            font=("Segoe UI", 8, "bold"),
            bg="#eff6ff",
            fg="#1d6fe8",
            bd=0,
            padx=10,
            pady=4,
            cursor="hand2",
            command=self._add_item_dialog,
        ).pack(side="left")
        tk.Label(tot_bar, textvariable=self.v_total_amt, font=("Segoe UI", 11, "bold"), bg="#ffffff", fg="#1d6fe8").pack(side="right")

        tk.Frame(left_card, bg="#e2e8f0", height=1).pack(fill="x", pady=(2, 10))

        # Bottom Buttons: Cancel | Save Purchase
        act_bar = tk.Frame(left_card, bg="#ffffff")
        act_bar.pack(fill="x")

        tk.Button(
            act_bar,
            text="💾  Save Purchase",
            font=("Segoe UI", 9, "bold"),
            bg="#1d6fe8",
            fg="#ffffff",
            bd=0,
            padx=16,
            pady=7,
            cursor="hand2",
            command=self._save_purchase,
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
            command=self._clear_po_items,
        ).pack(side="right")

        # Right Card: Purchase History
        right_card = tk.Frame(split, bg="#ffffff", highlightthickness=1, highlightbackground="#e2e8f0", padx=16, pady=14)
        right_card.grid(row=0, column=1, sticky="nsew", padx=(8, 0))

        r_hdr = tk.Frame(right_card, bg="#ffffff")
        r_hdr.pack(fill="x", pady=(0, 10))
        tk.Label(r_hdr, text="Purchase History", font=("Segoe UI", 12, "bold"), bg="#ffffff", fg="#0f172a").pack(side="left")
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

        ht_hdr = tk.Frame(right_card, bg="#f8fafc", pady=6)
        ht_hdr.pack(fill="x")
        for title, w in [("Invoice No.", 12), ("Date", 13), ("Supplier", 14), ("Total", 10)]:
            tk.Label(ht_hdr, text=title, font=("Segoe UI", 8, "bold"), bg="#f8fafc", fg="#475569", width=w, anchor="w").pack(side="left", padx=2)

        self._history_container = tk.Frame(right_card, bg="#ffffff")
        self._history_container.pack(fill="both", expand=True)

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

    def _render_po_rows(self):
        for w in self._items_container.winfo_children():
            w.destroy()

        total = 0.0
        for idx, it in enumerate(self.po_items):
            line_tot = float(it["qty"]) * float(it["cost"])
            total += line_tot

            row = tk.Frame(self._items_container, bg="#ffffff", pady=6)
            row.pack(fill="x")
            tk.Frame(self._items_container, bg="#f1f5f9", height=1).pack(fill="x")

            tk.Label(row, text=it["product_name"], font=("Segoe UI", 9), bg="#ffffff", fg="#1e293b", width=21, anchor="w").pack(side="left", padx=2)
            tk.Label(row, text=it["batch_code"], font=("Segoe UI", 8), bg="#ffffff", fg="#64748b", width=11, anchor="w").pack(side="left", padx=2)

            qty_var = tk.StringVar(value=str(it["qty"]))
            sb = ttk.Spinbox(
                row,
                from_=1,
                to=5000,
                textvariable=qty_var,
                width=5,
                font=("Segoe UI", 9),
                command=lambda i=idx, v=qty_var: self._update_po_qty(i, v.get()),
            )
            sb.pack(side="left", padx=(2, 10))
            sb.bind("<KeyRelease>", lambda e, i=idx, v=qty_var: self._update_po_qty(i, v.get()))

            tk.Label(row, text=f"{it['cost']:.2f}", font=("Segoe UI", 9), bg="#ffffff", fg="#334155", width=10, anchor="w").pack(side="left", padx=2)
            tk.Label(row, text=f"{line_tot:,.2f}", font=("Segoe UI", 9, "bold"), bg="#ffffff", fg="#0f172a", width=11, anchor="w").pack(side="left", padx=2)

        self.v_total_amt.set(f"Total Amount: ₹ {total:,.2f}")

    def _update_po_qty(self, idx, raw_val):
        try:
            q = max(1, int(raw_val))
            self.po_items[idx]["qty"] = q
            total = sum(it["qty"] * it["cost"] for it in self.po_items)
            self.v_total_amt.set(f"Total Amount: ₹ {total:,.2f}")
        except (ValueError, IndexError):
            pass

    def _add_item_dialog(self):
        dlg = tk.Toplevel(self)
        dlg.title("Add Purchase Item")
        dlg.geometry("400x220")
        dlg.configure(bg="#ffffff")
        dlg.transient(self.winfo_toplevel())
        dlg.grab_set()

        tk.Label(dlg, text="Select Product", font=("Segoe UI", 10, "bold"), bg="#ffffff", fg="#0f172a").pack(anchor="w", padx=16, pady=(14, 6))
        names = [f"{p[0]} ({p[1]}) - ₹{p[3]:.2f}" for p in self.PRODUCT_CHOICES]
        sel_var = tk.StringVar(value=names[0])
        cb = ttk.Combobox(dlg, textvariable=sel_var, values=names, state="readonly", font=("Segoe UI", 9))
        cb.pack(fill="x", padx=16, pady=4, ipady=2)

        q_row = tk.Frame(dlg, bg="#ffffff")
        q_row.pack(fill="x", padx=16, pady=8)
        tk.Label(q_row, text="Quantity:", font=("Segoe UI", 9, "bold"), bg="#ffffff", fg="#334155").pack(side="left")
        q_var = tk.StringVar(value="25")
        ttk.Spinbox(q_row, from_=1, to=2000, textvariable=q_var, width=8).pack(side="left", padx=10)

        def add_it():
            idx = max(0, cb.current())
            name, batch, _, cost = self.PRODUCT_CHOICES[idx]
            try:
                qty = max(1, int(q_var.get()))
            except ValueError:
                qty = 25
            self.po_items.append({"product_name": name, "batch_code": batch, "qty": qty, "cost": cost})
            self._render_po_rows()
            dlg.destroy()

        tk.Button(dlg, text="+ Add", font=("Segoe UI", 9, "bold"), bg="#1d6fe8", fg="#ffffff", bd=0, padx=14, pady=6, command=add_it).pack(anchor="e", padx=16, pady=12)

    def _quick_add_supplier(self):
        dlg = tk.Toplevel(self)
        dlg.title("Quick Add Supplier")
        dlg.geometry("340x170")
        dlg.configure(bg="#ffffff")
        dlg.transient(self.winfo_toplevel())
        dlg.grab_set()

        tk.Label(dlg, text="Supplier Name", font=("Segoe UI", 10, "bold"), bg="#ffffff", fg="#0f172a").pack(anchor="w", padx=16, pady=(16, 6))
        s_var = tk.StringVar()
        ttk.Entry(dlg, textvariable=s_var, font=("Segoe UI", 9)).pack(fill="x", padx=16, ipady=3)

        def save_s():
            nm = s_var.get().strip()
            if not nm:
                return
            if nm not in self.suppliers:
                self.suppliers.insert(0, nm)
            self.v_supplier.set(nm)
            dlg.destroy()

        tk.Button(dlg, text="Save Supplier", font=("Segoe UI", 9, "bold"), bg="#1d6fe8", fg="#ffffff", bd=0, padx=14, pady=6, command=save_s).pack(anchor="e", padx=16, pady=14)

    def _new_purchase_form(self):
        ensure_purchase_tables()
        conn = sqlite3.connect(DB_PATH)
        try:
            cur = conn.cursor()
            cur.execute("SELECT COUNT(*) FROM purchase_header")
            next_po = 2032 + int(cur.fetchone()[0])
            self.v_invoice_no.set(f"PUR-{next_po}")
        except sqlite3.Error:
            self.v_invoice_no.set("PUR-2032")
        finally:
            conn.close()

        self.v_purchase_date.set(datetime.now().strftime("%d/%m/%Y"))
        self.po_items = [
            {"product_name": "Amoxicillin 250 mg", "batch_code": "AMX2601", "qty": 100, "cost": 60.00},
            {"product_name": "Cetirizine 10 mg", "batch_code": "CTZ1009", "qty": 50, "cost": 32.00},
        ]
        self._render_po_rows()

    def _clear_po_items(self):
        self.po_items = []
        self._render_po_rows()

    def _save_purchase(self):
        if not self.po_items:
            messagebox.showwarning("Empty Order", "Please add at least one item before saving.", parent=self)
            return

        sup = self.v_supplier.get().strip() or "MedPlus Distributors"
        po_no = self.v_invoice_no.get().strip() or "PUR-2032"
        p_date = self.v_purchase_date.get().strip() or datetime.now().strftime("%d %b %Y")
        total = sum(it["qty"] * it["cost"] for it in self.po_items)

        ensure_purchase_tables()
        conn = sqlite3.connect(DB_PATH)
        try:
            cur = conn.cursor()
            cur.execute(
                """INSERT INTO purchase_header (purchase_date, total_amount, status, po_number, supplier_name)
                   VALUES (?, ?, 'Received', ?, ?)""",
                (p_date, total, po_no, sup),
            )
            pid = cur.lastrowid
            for it in self.po_items:
                amt = float(it["qty"]) * float(it["cost"])
                cur.execute(
                    """INSERT INTO purchase_items (purchase_id, product_name, batch_code, quantity, rate, amount)
                       VALUES (?, ?, ?, ?, ?, ?)""",
                    (pid, it["product_name"], it["batch_code"], it["qty"], it["cost"], amt),
                )
                cur.execute(
                    "UPDATE products SET stock_qty = stock_qty + ? WHERE product_name = ?",
                    (it["qty"], it["product_name"]),
                )
            conn.commit()
        finally:
            conn.close()

        self._render_purchase_history()
        messagebox.showinfo("Purchase Saved", f"Purchase Order {po_no} saved for {sup}\nTotal Amount: ₹ {total:,.2f}", parent=self)

    def _render_purchase_history(self):
        for w in self._history_container.winfo_children():
            w.destroy()

        rows = fetch_purchase_history()
        for po, dt, sup, tot in rows[:5]:
            r = tk.Frame(self._history_container, bg="#ffffff", pady=7)
            r.pack(fill="x")
            tk.Frame(self._history_container, bg="#f1f5f9", height=1).pack(fill="x")

            tk.Label(r, text=po, font=("Segoe UI", 8, "bold"), bg="#ffffff", fg="#1e293b", width=12, anchor="w").pack(side="left", padx=2)
            tk.Label(r, text=dt, font=("Segoe UI", 8), bg="#ffffff", fg="#475569", width=13, anchor="w").pack(side="left", padx=2)
            tk.Label(r, text=sup, font=("Segoe UI", 8), bg="#ffffff", fg="#1e293b", width=14, anchor="w").pack(side="left", padx=2)
            tk.Label(r, text=tot, font=("Segoe UI", 8, "bold"), bg="#ffffff", fg="#0f172a", width=10, anchor="w").pack(side="left", padx=2)

    def _change_page(self, p):
        if p in ("1", "2", "3"):
            self._page_num = int(p)
        elif p == "<" and self._page_num > 1:
            self._page_num -= 1
        elif p == ">" and self._page_num < 3:
            self._page_num += 1
        self._render_purchase_history()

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


def render_purchases_module(viewport, card_bg="#ffffff", text_muted="#64748b", theme=None, on_navigate=None, on_logout=None):
    for w in viewport.winfo_children():
        w.destroy()
    page = PurchasesPage(viewport, on_navigate=on_navigate, on_logout=on_logout, embedded=True)
    page.pack(fill="both", expand=True)
    return page


if __name__ == "__main__":
    root = tk.Tk()
    root.title("PharmaFlow IMS - Purchase Management")
    root.geometry("1380x820")
    root.minsize(1100, 680)
    app = PurchasesPage(root, embedded=False)
    app.pack(fill="both", expand=True)
    root.mainloop()

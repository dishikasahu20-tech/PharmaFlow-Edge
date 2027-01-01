# stock.py
import math
import sqlite3
import tkinter as tk
from tkinter import ttk, messagebox

from database import DB_PATH, get_db_connection, self_heal_database


def ensure_stock_tables():
    self_heal_database()


def _get_low_stock_threshold() -> int:
    conn = get_db_connection()
    if not conn:
        return 10
    try:
        cur = conn.cursor()
        cur.execute("SELECT low_stock_threshold FROM app_settings WHERE id = 1")
        r = cur.fetchone()
        if r and r["low_stock_threshold"] is not None:
            return max(1, int(r["low_stock_threshold"]))
    except Exception:
        pass
    finally:
        conn.close()
    return 10


def fetch_stock_rows(threshold: int | None = None):
    self_heal_database()
    if threshold is None:
        threshold = _get_low_stock_threshold()

    conn = get_db_connection()
    if not conn:
        return []

    try:
        cur = conn.cursor()
        cur.execute(
            """SELECT product_id, product_name, stock_qty, batch_no, expiry_date, category_name
               FROM products
               ORDER BY product_id"""
        )
        rows = cur.fetchall()
        out = []
        for idx, r in enumerate(rows, start=1):
            qty = max(0, int(r["stock_qty"] or 0))
            if qty == 0:
                st = "Out of Stock"
            elif qty <= threshold:
                st = "Low Stock"
            else:
                st = "In Stock"
            out.append({
                "id": r["product_id"],
                "name": r["product_name"],
                "category": r["category_name"] or "Tablets",
                "batch": r["batch_no"] or f"BCH{2400 + idx}",
                "qty": qty,
                "expiry": r["expiry_date"] or "30-08-2027",
                "status": st,
            })
        return out
    except sqlite3.Error:
        return []
    finally:
        conn.close()


def fetch_stock_movements(limit: int = 4):
    conn = get_db_connection()
    if not conn:
        return []
    movements = []
    try:
        cur = conn.cursor()
        try:
            cur.execute(
                """SELECT sd.quantity, COALESCE(s.sale_date, 'Recent') AS dt, sd.sale_detail_id AS sid
                   FROM sales_details sd
                   LEFT JOIN sales_header s ON sd.sale_id = s.sale_id
                   ORDER BY sd.sale_detail_id DESC
                   LIMIT ?""",
                (limit,),
            )
            for r in cur.fetchall():
                q = int(r["quantity"] or 0)
                movements.append((int(r["sid"] or 0) + 100000, "🛒 Sale", str(r["dt"])[:12], f"- {q}", "#ef4444"))
        except sqlite3.Error:
            pass

        try:
            cur.execute(
                """SELECT pd.quantity, COALESCE(p.purchase_date, 'Recent') AS dt, pd.purchase_detail_id AS pid
                   FROM purchase_details pd
                   LEFT JOIN purchase_header p ON pd.purchase_id = p.purchase_id
                   ORDER BY pd.purchase_detail_id DESC
                   LIMIT ?""",
                (limit,),
            )
            for r in cur.fetchall():
                q = int(r["quantity"] or 0)
                movements.append((int(r["pid"] or 0), "📥 Purchase", str(r["dt"])[:12], f"+ {q}", "#16a34a"))
        except sqlite3.Error:
            pass

        movements.sort(key=lambda x: x[0], reverse=True)
        return [(m[1], m[2], m[3], m[4]) for m in movements[:limit]]
    finally:
        conn.close()


class StockPage(tk.Frame):
    """PharmaFlow IMS Stock Management screen synced with SQLite & self-healing DB."""

    def __init__(self, parent, on_navigate=None, on_logout=None, embedded=False):
        super().__init__(parent, bg="#f4f7fb")
        self.on_navigate = on_navigate
        self.on_logout = on_logout
        self.embedded = embedded

        self.threshold = _get_low_stock_threshold()
        self.stock_items = fetch_stock_rows(self.threshold)
        self.v_search = tk.StringVar()
        self.v_cat = tk.StringVar(value="All Categories")
        self.v_status = tk.StringVar(value="All Status")

        self._page_num = 1
        self._page_size = 5
        self._table_container = None
        self._pag_container = None
        self._alerts_container = None
        self._mov_container = None
        self._kpi_labels = {}

        self._build_ui()
        self.refresh_stock()

    def _build_ui(self):
        if not self.embedded:
            top_bar = tk.Frame(self, bg="#ffffff", height=54, highlightthickness=1, highlightbackground="#e2e8f0")
            top_bar.pack(fill="x", side="top")
            top_bar.pack_propagate(False)

            right_hdr = tk.Frame(top_bar, bg="#ffffff")
            right_hdr.pack(side="right", padx=22)

            tk.Label(right_hdr, text="📅  07 Dec 2026", font=("Segoe UI", 9, "bold"), bg="#ffffff", fg="#334155").pack(side="left", padx=12)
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
        self._build_content_grid(main_area)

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
        tk.Label(b_txt, text="Self-Healing Ops", font=("Segoe UI", 8), bg="#081c3a", fg="#34d399").pack(anchor="w")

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
            ("🤖", "AI Assistant"),
        ]

        for icon, label in modules:
            is_active = label == "Stock"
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
                pady=8,
                cursor="hand2",
                command=lambda m=label: self._nav_module(m),
            )
            btn.pack(fill="x", pady=1)

    def _build_header_banner(self, parent):
        banner = tk.Frame(parent, bg="#f4f7fb")
        banner.pack(fill="x", pady=(0, 12))

        left = tk.Frame(banner, bg="#f4f7fb")
        left.pack(side="left")

        icon_box = tk.Frame(left, bg="#e0ecff", width=44, height=44, highlightthickness=1, highlightbackground="#bfdbfe")
        icon_box.pack(side="left", padx=(0, 12))
        icon_box.pack_propagate(False)
        tk.Label(icon_box, text="📦", font=("Segoe UI", 17), bg="#e0ecff", fg="#1d6fe8").place(relx=0.5, rely=0.5, anchor="center")

        title_col = tk.Frame(left, bg="#f4f7fb")
        title_col.pack(side="left")
        tk.Label(title_col, text="Stock Management", font=("Segoe UI", 17, "bold"), bg="#f4f7fb", fg="#0f172a").pack(anchor="w")
        tk.Label(
            title_col,
            text=f"Monitor medicine stock & batch quantities (Low Stock ≤ {self.threshold} units)",
            font=("Segoe UI", 9),
            bg="#f4f7fb",
            fg="#64748b",
        ).pack(anchor="w")

        tk.Button(
            banner,
            text="↻  Refresh & Heal",
            font=("Segoe UI", 9, "bold"),
            bg="#ffffff",
            fg="#1e293b",
            highlightthickness=1,
            highlightbackground="#cbd5e1",
            bd=0,
            padx=14,
            pady=7,
            cursor="hand2",
            command=self.refresh_stock,
        ).pack(side="right")

    def _build_kpi_row(self, parent):
        row = tk.Frame(parent, bg="#f4f7fb")
        row.pack(fill="x", pady=(0, 12))
        for i in range(4):
            row.columnconfigure(i, weight=1, uniform="tkpi")

        specs = [
            ("total_stock", "Total Stock", "0", "Live Units", "#15803d", "📦", "#dbeafe", "#1d6fe8", "#eff6ff", "#bfdbfe"),
            ("low_stock", "Low Stock", "0", f"≤ {self.threshold} units", "#dc2626", "⚠️", "#dcfce7", "#16a34a", "#f0fdf4", "#bbf7d0"),
            ("tracked_skus", "Tracked SKUs", "0", "Active Batches", "#15803d", "⏳", "#ede9fe", "#7c3aed", "#f5f3ff", "#ddd6fe"),
            ("out_stock", "Out of Stock", "0", "0 units left", "#ea580c", "📦", "#ffedd5", "#ea580c", "#fff7ed", "#fed7aa"),
        ]

        for idx, (key, title, val, delta, d_col, icon, ibg, ifg, cbg, border_c) in enumerate(specs):
            card = tk.Frame(row, bg=cbg, highlightthickness=1, highlightbackground=border_c, padx=14, pady=10)
            card.grid(row=0, column=idx, sticky="nsew", padx=(0 if idx == 0 else 6, 0 if idx == 3 else 6))

            top = tk.Frame(card, bg=cbg)
            top.pack(fill="x")

            ib = tk.Frame(top, bg=ibg, width=36, height=36)
            ib.pack(side="left", padx=(0, 10))
            ib.pack_propagate(False)
            tk.Label(ib, text=icon, font=("Segoe UI", 14), bg=ibg, fg=ifg).place(relx=0.5, rely=0.5, anchor="center")

            mid = tk.Frame(top, bg=cbg)
            mid.pack(side="left", fill="x", expand=True)
            tk.Label(mid, text=title, font=("Segoe UI", 9, "bold"), bg=cbg, fg="#334155").pack(anchor="w")
            lbl_v = tk.Label(mid, text=val, font=("Segoe UI", 16, "bold"), bg=cbg, fg="#0f172a")
            lbl_v.pack(anchor="w")

            tk.Label(card, text=delta, font=("Segoe UI", 8, "bold"), bg=cbg, fg=d_col).pack(anchor="w", padx=(46, 0), pady=(2, 0))
            self._kpi_labels[key] = lbl_v

    def _build_content_grid(self, parent):
        grid = tk.Frame(parent, bg="#f4f7fb")
        grid.pack(fill="both", expand=True)
        grid.columnconfigure(0, weight=5, uniform="stcol")
        grid.columnconfigure(1, weight=2, uniform="stcol")
        grid.rowconfigure(0, weight=1)

        left_card = tk.Frame(grid, bg="#ffffff", highlightthickness=1, highlightbackground="#e2e8f0", padx=16, pady=14)
        left_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        tk.Label(left_card, text="Stock Overview", font=("Segoe UI", 12, "bold"), bg="#ffffff", fg="#0f172a").pack(anchor="w", pady=(0, 10))

        flt_row = tk.Frame(left_card, bg="#ffffff")
        flt_row.pack(fill="x", pady=(0, 10))

        s_wrap = tk.Frame(flt_row, bg="#f8fafc", highlightthickness=1, highlightbackground="#cbd5e1")
        s_wrap.pack(side="left", fill="x", expand=True, padx=(0, 8))
        tk.Label(s_wrap, text="🔍", font=("Segoe UI", 9), bg="#f8fafc", fg="#64748b", padx=6).pack(side="left")
        ent_s = tk.Entry(s_wrap, textvariable=self.v_search, font=("Segoe UI", 9), bg="#f8fafc", fg="#334155", bd=0)
        ent_s.pack(side="left", fill="x", expand=True, pady=5)
        ent_s.insert(0, "Search medicine...")
        ent_s.bind("<FocusIn>", lambda e: ent_s.get() == "Search medicine..." and ent_s.delete(0, "end"))
        ent_s.bind("<KeyRelease>", lambda e: self._on_filter_change())

        cb_cat = ttk.Combobox(
            flt_row,
            textvariable=self.v_cat,
            values=["All Categories", "Tablets", "Capsules", "Vitamins", "Pain Relief", "Syrups", "General"],
            state="readonly",
            width=15,
            font=("Segoe UI", 9),
        )
        cb_cat.pack(side="left", padx=(0, 8), ipady=2)
        cb_cat.bind("<<ComboboxSelected>>", lambda e: self._on_filter_change())

        cb_st = ttk.Combobox(
            flt_row,
            textvariable=self.v_status,
            values=["All Status", "In Stock", "Low Stock", "Out of Stock"],
            state="readonly",
            width=12,
            font=("Segoe UI", 9),
        )
        cb_st.pack(side="left", ipady=2)
        cb_st.bind("<<ComboboxSelected>>", lambda e: self._on_filter_change())

        th = tk.Frame(left_card, bg="#f8fafc", pady=6)
        th.pack(fill="x")
        for title, w in [("Product Name", 21), ("Batch No.", 11), ("Quantity", 9), ("Expiry Date", 12), ("Status", 11), ("Action", 8)]:
            tk.Label(th, text=title, font=("Segoe UI", 8, "bold"), bg="#f8fafc", fg="#475569", width=w, anchor="w").pack(side="left", padx=2)

        self._table_container = tk.Frame(left_card, bg="#ffffff")
        self._table_container.pack(fill="both", expand=True)

        self._pag_container = tk.Frame(left_card, bg="#ffffff")
        self._pag_container.pack(fill="x", pady=(8, 0))

        right_col = tk.Frame(grid, bg="#f4f7fb")
        right_col.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        right_col.rowconfigure(0, weight=1)
        right_col.rowconfigure(1, weight=1)
        right_col.columnconfigure(0, weight=1)

        alerts_card = tk.Frame(right_col, bg="#ffffff", highlightthickness=1, highlightbackground="#e2e8f0", padx=14, pady=12)
        alerts_card.grid(row=0, column=0, sticky="nsew", pady=(0, 8))

        ah = tk.Frame(alerts_card, bg="#ffffff")
        ah.pack(fill="x", pady=(0, 8))
        tk.Label(ah, text="🔔  Stock Alerts", font=("Segoe UI", 10, "bold"), bg="#ffffff", fg="#0f172a").pack(side="left")
        tk.Button(
            ah,
            text="View All →",
            font=("Segoe UI", 8, "bold"),
            bg="#ffffff",
            fg="#1d6fe8",
            bd=0,
            cursor="hand2",
            command=lambda: self._nav_module("Reports"),
        ).pack(side="right")

        self._alerts_container = tk.Frame(alerts_card, bg="#ffffff")
        self._alerts_container.pack(fill="both", expand=True)

        mov_card = tk.Frame(right_col, bg="#ffffff", highlightthickness=1, highlightbackground="#e2e8f0", padx=14, pady=12)
        mov_card.grid(row=1, column=0, sticky="nsew")

        mh = tk.Frame(mov_card, bg="#ffffff")
        mh.pack(fill="x", pady=(0, 8))
        tk.Label(mh, text="Stock Movements", font=("Segoe UI", 10, "bold"), bg="#ffffff", fg="#0f172a").pack(side="left")
        tk.Button(
            mh,
            text="View All →",
            font=("Segoe UI", 8, "bold"),
            bg="#ffffff",
            fg="#1d6fe8",
            bd=0,
            cursor="hand2",
            command=lambda: self._nav_module("Reports"),
        ).pack(side="right")

        self._mov_container = tk.Frame(mov_card, bg="#ffffff")
        self._mov_container.pack(fill="both", expand=True)

    def _on_filter_change(self):
        self._page_num = 1
        self._render_stock_rows()

    def refresh_stock(self):
        self.threshold = _get_low_stock_threshold()
        self.stock_items = fetch_stock_rows(self.threshold)
        tot_units = sum(int(x["qty"]) for x in self.stock_items)
        low_cnt = sum(1 for x in self.stock_items if x["status"] == "Low Stock")
        out_cnt = sum(1 for x in self.stock_items if x["status"] == "Out of Stock")

        self._kpi_labels["total_stock"].config(text=f"{tot_units:,}")
        self._kpi_labels["low_stock"].config(text=str(low_cnt))
        self._kpi_labels["tracked_skus"].config(text=str(len(self.stock_items)))
        self._kpi_labels["out_stock"].config(text=str(out_cnt))

        self._render_alerts()
        self._render_movements()
        self._render_stock_rows()

    def _render_alerts(self):
        if not self._alerts_container:
            return
        for w in self._alerts_container.winfo_children():
            w.destroy()

        alerts = [x for x in self.stock_items if x["status"] in ("Out of Stock", "Low Stock")][:3]
        if not alerts:
            tk.Label(
                self._alerts_container,
                text="✓ All stock levels are above threshold.",
                font=("Segoe UI", 8, "bold"),
                bg="#ffffff",
                fg="#15803d",
            ).pack(anchor="w", pady=4)
            return

        for it in alerts:
            col = "#dc2626" if it["status"] == "Out of Stock" else "#ea580c"
            sub = "Out of stock (0 left)" if it["qty"] == 0 else f"Only {it['qty']} left (Batch {it['batch']})"
            tk.Label(self._alerts_container, text=f"•  {it['name']}", font=("Segoe UI", 8, "bold"), bg="#ffffff", fg=col, anchor="w").pack(anchor="w")
            tk.Label(self._alerts_container, text=f"   {sub}", font=("Segoe UI", 8), bg="#ffffff", fg="#475569", anchor="w").pack(anchor="w", pady=(0, 5))

    def _render_movements(self):
        if not self._mov_container:
            return
        for w in self._mov_container.winfo_children():
            w.destroy()

        mov_rows = fetch_stock_movements(limit=4)
        if not mov_rows:
            tk.Label(
                self._mov_container,
                text="No recent sale/purchase movements yet.",
                font=("Segoe UI", 8),
                bg="#ffffff",
                fg="#64748b",
            ).pack(anchor="w", pady=4)
            return

        for typ, dt, delta, dcol in mov_rows:
            mr = tk.Frame(self._mov_container, bg="#ffffff", pady=3)
            mr.pack(fill="x")
            tk.Label(mr, text=typ, font=("Segoe UI", 8, "bold"), bg="#ffffff", fg="#1e293b", width=11, anchor="w").pack(side="left")
            tk.Label(mr, text=dt, font=("Segoe UI", 8), bg="#ffffff", fg="#64748b", width=12, anchor="w").pack(side="left")
            tk.Label(mr, text=delta, font=("Segoe UI", 8, "bold"), bg="#ffffff", fg=dcol, anchor="e").pack(side="right")

    def _get_filtered_items(self):
        q = self.v_search.get().strip().lower()
        if q == "search medicine...":
            q = ""
        cat_f = self.v_cat.get()
        st_f = self.v_status.get()

        filtered = []
        for item in self.stock_items:
            if q and q not in item["name"].lower() and q not in item["batch"].lower():
                continue
            if cat_f != "All Categories" and item["category"].lower() != cat_f.lower():
                continue
            if st_f != "All Status" and item["status"] != st_f:
                continue
            filtered.append(item)
        return filtered

    def _render_pagination(self, total_items: int):
        for w in self._pag_container.winfo_children():
            w.destroy()

        total_pages = max(1, math.ceil(total_items / self._page_size))
        if self._page_num > total_pages:
            self._page_num = total_pages

        pag_inner = tk.Frame(self._pag_container, bg="#ffffff")
        pag_inner.pack(side="right")

        tk.Label(
            self._pag_container,
            text=f"Showing {total_items} item(s) • Page {self._page_num} of {total_pages}",
            font=("Segoe UI", 8),
            bg="#ffffff",
            fg="#64748b",
        ).pack(side="left")

        buttons = ["<"] + [str(i) for i in range(1, min(total_pages, 5) + 1)] + [">"]
        for lbl in buttons:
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
                command=lambda p=lbl, tp=total_pages: self._change_page(p, tp),
            ).pack(side="left", padx=2)

    def _render_stock_rows(self):
        for w in self._table_container.winfo_children():
            w.destroy()

        filtered = self._get_filtered_items()
        self._render_pagination(len(filtered))

        start = (self._page_num - 1) * self._page_size
        page_items = filtered[start : start + self._page_size]

        if not page_items:
            tk.Label(
                self._table_container,
                text="No matching stock items found.",
                font=("Segoe UI", 9),
                bg="#ffffff",
                fg="#64748b",
            ).pack(pady=20)
            return

        for it in page_items:
            row = tk.Frame(self._table_container, bg="#ffffff", pady=6)
            row.pack(fill="x")
            tk.Frame(self._table_container, bg="#f1f5f9", height=1).pack(fill="x")

            tk.Label(row, text=it["name"], font=("Segoe UI", 9), bg="#ffffff", fg="#1e293b", width=21, anchor="w").pack(side="left", padx=2)
            tk.Label(row, text=it["batch"], font=("Segoe UI", 8), bg="#ffffff", fg="#64748b", width=11, anchor="w").pack(side="left", padx=2)
            tk.Label(row, text=str(it["qty"]), font=("Segoe UI", 9, "bold"), bg="#ffffff", fg="#0f172a", width=9, anchor="w").pack(side="left", padx=2)
            tk.Label(row, text=it["expiry"], font=("Segoe UI", 8), bg="#ffffff", fg="#334155", width=12, anchor="w").pack(side="left", padx=2)

            if it["status"] == "In Stock":
                b_bg, b_fg = "#dcfce7", "#15803d"
            elif it["status"] == "Low Stock":
                b_bg, b_fg = "#ffedd5", "#c2410c"
            else:
                b_bg, b_fg = "#fee2e2", "#dc2626"

            tk.Label(row, text=it["status"], font=("Segoe UI", 7, "bold"), bg=b_bg, fg=b_fg, padx=8, pady=2).pack(side="left", padx=4)

            act_f = tk.Frame(row, bg="#ffffff")
            act_f.pack(side="right", padx=2)
            tk.Button(
                act_f,
                text="✏",
                font=("Segoe UI", 8),
                bg="#eff6ff",
                fg="#1d6fe8",
                bd=0,
                padx=5,
                pady=1,
                cursor="hand2",
                command=lambda item=it: self._edit_qty_dialog(item),
            ).pack(side="left", padx=2)

            tk.Button(
                act_f,
                text="🗑",
                font=("Segoe UI", 8),
                bg="#fee2e2",
                fg="#ef4444",
                bd=0,
                padx=5,
                pady=1,
                cursor="hand2",
                command=lambda item=it: self._delete_stock_item(item),
            ).pack(side="left", padx=2)

    def _edit_qty_dialog(self, item):
        dlg = tk.Toplevel(self)
        dlg.title("Update Stock Quantity")
        dlg.geometry("320x170")
        dlg.configure(bg="#ffffff")
        dlg.transient(self.winfo_toplevel())
        dlg.grab_set()

        tk.Label(dlg, text=item["name"], font=("Segoe UI", 10, "bold"), bg="#ffffff", fg="#0f172a").pack(anchor="w", padx=16, pady=(14, 6))
        q_var = tk.StringVar(value=str(item["qty"]))
        ttk.Entry(dlg, textvariable=q_var, font=("Segoe UI", 9)).pack(fill="x", padx=16, ipady=3)

        def save_q():
            try:
                new_q = max(0, int(q_var.get()))
            except ValueError:
                return
            conn = get_db_connection()
            if conn:
                try:
                    conn.execute("UPDATE products SET stock_qty = ? WHERE product_id = ?", (new_q, item["id"]))
                    conn.commit()
                except sqlite3.Error:
                    pass
                finally:
                    conn.close()
            dlg.destroy()
            self.refresh_stock()

        tk.Button(dlg, text="Save", font=("Segoe UI", 9, "bold"), bg="#1d6fe8", fg="#ffffff", bd=0, padx=14, pady=6, command=save_q).pack(anchor="e", padx=16, pady=14)

    def _delete_stock_item(self, item):
        if messagebox.askyesno("Delete Product Stock", f"Delete {item['name']} from inventory database?", parent=self):
            conn = get_db_connection()
            if conn:
                try:
                    conn.execute("DELETE FROM products WHERE product_id = ?", (item["id"],))
                    conn.commit()
                except sqlite3.Error:
                    pass
                finally:
                    conn.close()
            self.refresh_stock()

    def _change_page(self, p, total_pages=3):
        if p.isdigit():
            self._page_num = min(total_pages, max(1, int(p)))
        elif p == "<" and self._page_num > 1:
            self._page_num -= 1
        elif p == ">" and self._page_num < total_pages:
            self._page_num += 1
        self._render_stock_rows()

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


def render_stock_module(viewport, card_bg="#ffffff", text_muted="#64748b", theme=None, on_navigate=None, on_logout=None):
    for w in viewport.winfo_children():
        w.destroy()
    page = StockPage(viewport, on_navigate=on_navigate, on_logout=on_logout, embedded=True)
    page.pack(fill="both", expand=True)
    return page


if __name__ == "__main__":
    root = tk.Tk()
    root.title("PharmaFlow IMS - Stock Management")
    root.geometry("1380x820")
    root.minsize(1100, 680)
    app = StockPage(root, embedded=False)
    app.pack(fill="both", expand=True)
    root.mainloop()

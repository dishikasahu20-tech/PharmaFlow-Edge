import os
import sqlite3
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "pharmaflow.db")


def _safe_query_scalar(cur, sql, params=(), default=0.0):
    try:
        cur.execute(sql, params)
        row = cur.fetchone()
        if row is None or row[0] is None:
            return default
        return row[0]
    except sqlite3.Error:
        return default


def load_reports_summary(date_range="01 Oct 2026 - 16 Oct 2026", period="This Month", report_type="Sales Report"):
    """Loads report metrics, chart points, category breakdown, and recent transactions."""
    summary = {
        "total_sales": 45250.0,
        "sales_delta": "+12% vs last month",
        "total_purchases": 32400.0,
        "purchases_delta": "+8% vs last month",
        "net_profit": 12850.0,
        "profit_delta": "+15% vs last month",
        "total_sold": 1245,
        "sold_delta": "+10% vs last month",
        "trend_points": [12.5, 16.5, 20.0, 19.0, 24.8, 25.0, 27.2, 26.0, 31.0, 31.5, 38.0],
        "trend_labels": ["1 Oct", "", "", "4 Oct", "", "", "7 Oct", "", "", "10 Oct", "", "", "13 Oct", "", "", "16 Oct"],
        "categories": [
            ("Analgesics", 42, "#0a84ff"),
            ("Antibiotics", 28, "#f59e0b"),
            ("Vitamins", 15, "#6ee7b7"),
            ("Others", 15, "#f87171"),
        ],
        "transactions": [
            ("16 Oct 2026", "Sale", "INV-1045", "Aarav Sharma", "₹ 1,250", "Completed"),
            ("15 Oct 2026", "Purchase", "PUR-2031", "MedPlus Distributors", "₹ 8,500", "Received"),
            ("14 Oct 2026", "Sale", "INV-1044", "Neha Gupta", "₹ 2,800", "Completed"),
            ("13 Oct 2026", "Purchase", "PUR-2030", "LifeCare Pharma", "₹ 6,200", "Received"),
            ("12 Oct 2026", "Sale", "INV-1043", "Rohit Mehta", "₹ 950", "Completed"),
        ],
    }

    if not os.path.exists(DB_PATH):
        return summary

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        cur = conn.cursor()
        db_sales = _safe_query_scalar(cur, "SELECT COALESCE(SUM(total_amount), 0) FROM sales_header", default=0.0)
        db_purchases = _safe_query_scalar(cur, "SELECT COALESCE(SUM(total_amount), 0) FROM purchase_header", default=0.0)
        db_sold = _safe_query_scalar(cur, "SELECT COALESCE(SUM(quantity), 0) FROM sales_details", default=0)

        if float(db_sales) > 0:
            summary["total_sales"] = float(db_sales)
        if float(db_purchases) > 0:
            summary["total_purchases"] = float(db_purchases)
        summary["net_profit"] = summary["total_sales"] - summary["total_purchases"]
        if int(db_sold) > 0:
            summary["total_sold"] = int(db_sold)

        rows = []
        try:
            cur.execute("""
                SELECT sale_date AS dt, 'Sale' AS typ, ('INV-' || sale_id) AS inv,
                       COALESCE(CAST(customer_id AS TEXT), 'Walk-in') AS party,
                       total_amount AS amt, 'Completed' AS st
                FROM sales_header
                ORDER BY sale_id DESC LIMIT 3
            """)
            for r in cur.fetchall():
                rows.append((r["dt"], r["typ"], r["inv"], r["party"], f"₹ {float(r['amt']):,.0f}", r["st"]))
        except sqlite3.Error:
            pass

        try:
            cur.execute("""
                SELECT purchase_date AS dt, 'Purchase' AS typ,
                       COALESCE(po_number, 'PUR-' || purchase_id) AS inv,
                       COALESCE(supplier_name, 'Supplier') AS party,
                       total_amount AS amt, COALESCE(status, 'Received') AS st
                FROM purchase_header
                ORDER BY purchase_id DESC LIMIT 2
            """)
            for r in cur.fetchall():
                rows.append((r["dt"], r["typ"], r["inv"], r["party"], f"₹ {float(r['amt']):,.0f}", r["st"]))
        except sqlite3.Error:
            pass

        if rows:
            summary["transactions"] = rows[:5]
    finally:
        conn.close()

    if period == "Last Month":
        summary["trend_points"] = [10.0, 14.0, 15.5, 18.0, 17.2, 21.0, 22.5, 24.0, 25.5, 28.0, 30.0]
    elif period == "Custom":
        summary["trend_points"] = [14.0, 18.0, 17.0, 22.0, 26.0, 24.5, 29.0, 32.0, 30.5, 34.0, 36.5]

    return summary


class ReportsPage(tk.Frame):
    """Exact visual layout for PharmaFlow IMS Reports screen."""

    REPORT_TYPES = [
        ("📈", "Sales Report"),
        ("🛒", "Purchase Report"),
        ("📉", "Profit & Loss"),
        ("📦", "Stock Report"),
        ("⚠️", "Low Stock Report"),
        ("📅", "Expiry Report"),
        ("👥", "Customer Report"),
        ("🚚", "Supplier Report"),
    ]

    def __init__(self, parent, on_navigate=None, on_logout=None, embedded=False):
        super().__init__(parent, bg="#f4f7fb")
        self.on_navigate = on_navigate
        self.on_logout = on_logout
        self.embedded = embedded

        self.active_report = "Sales Report"
        self.active_period = "This Month"
        self.v_date_range = tk.StringVar(value="01 Oct 2026 - 16 Oct 2026")
        self.v_export_fmt = tk.StringVar(value="Export Report")

        self._rep_btns = {}
        self._period_btns = {}
        self._kpi_refs = {}
        self._trend_canvas = None
        self._donut_canvas = None
        self._tx_body = None

        self._build_ui()
        self.refresh_reports()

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
            is_active = label == "Reports"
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
        tk.Label(icon_box, text="📊", font=("Segoe UI", 17), bg="#e0ecff", fg="#1d6fe8").place(relx=0.5, rely=0.5, anchor="center")

        title_col = tk.Frame(left, bg="#f4f7fb")
        title_col.pack(side="left")
        tk.Label(title_col, text="Reports", font=("Segoe UI", 17, "bold"), bg="#f4f7fb", fg="#0f172a").pack(anchor="w")
        tk.Label(title_col, text="View detailed reports and business insights", font=("Segoe UI", 9), bg="#f4f7fb", fg="#64748b").pack(anchor="w")

        right = tk.Frame(banner, bg="#f4f7fb")
        right.pack(side="right")

        date_wrap = tk.Frame(right, bg="#ffffff", highlightthickness=1, highlightbackground="#cbd5e1", padx=10, pady=6)
        date_wrap.pack(side="left", padx=(0, 10))
        tk.Label(date_wrap, text="📅", font=("Segoe UI", 9), bg="#ffffff", fg="#1d6fe8").pack(side="left", padx=(0, 6))
        cb_range = ttk.Combobox(
            date_wrap,
            textvariable=self.v_date_range,
            values=["01 Oct 2026 - 16 Oct 2026", "01 Nov 2026 - 30 Nov 2026", "01 Dec 2026 - 07 Dec 2026"],
            state="readonly",
            width=22,
            font=("Segoe UI", 9),
        )
        cb_range.pack(side="left")
        cb_range.bind("<<ComboboxSelected>>", lambda e: self.refresh_reports())

        export_btn = tk.Button(
            right,
            text="⬇  Export Report  ▾",
            font=("Segoe UI", 9, "bold"),
            bg="#1d6fe8",
            fg="#ffffff",
            activebackground="#155ec7",
            activeforeground="#ffffff",
            bd=0,
            padx=14,
            pady=8,
            cursor="hand2",
            command=self._export_report,
        )
        export_btn.pack(side="left")

    def _build_kpi_row(self, parent):
        row = tk.Frame(parent, bg="#f4f7fb")
        row.pack(fill="x", pady=(0, 12))
        for i in range(4):
            row.columnconfigure(i, weight=1, uniform="kpi")

        cards_spec = [
            ("sales", "Total Sales", "₹ 45,250", "↑ +12% vs last month", "🛒", "#dbeafe", "#1d6fe8", "#eff6ff", "#bfdbfe"),
            ("purchases", "Total Purchases", "₹ 32,400", "↑ +8% vs last month", "👛", "#dcfce7", "#16a34a", "#f0fdf4", "#bbf7d0"),
            ("profit", "Net Profit", "₹ 12,850", "↑ +15% vs last month", "💰", "#ede9fe", "#7c3aed", "#f5f3ff", "#ddd6fe"),
            ("sold", "Total Products Sold", "1,245", "↑ +10% vs last month", "📦", "#ffedd5", "#ea580c", "#fff7ed", "#fed7aa"),
        ]

        for idx, (key, title, val, delta, icon, ibg, ifg, cbg, border_c) in enumerate(cards_spec):
            card = tk.Frame(row, bg=cbg, highlightthickness=1, highlightbackground=border_c, padx=14, pady=12)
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
            lbl_val = tk.Label(mid, text=val, font=("Segoe UI", 16, "bold"), bg=cbg, fg="#0f172a")
            lbl_val.pack(anchor="w")

            mini_bars = tk.Canvas(top, width=34, height=28, bg=cbg, highlightthickness=0)
            mini_bars.pack(side="right", anchor="s")
            heights = [8, 12, 16, 20, 25]
            for b_i, h in enumerate(heights):
                x0 = b_i * 6 + 2
                mini_bars.create_rectangle(x0, 26 - h, x0 + 4, 26, fill=ifg, outline="")

            lbl_delta = tk.Label(card, text=delta, font=("Segoe UI", 8, "bold"), bg=cbg, fg="#15803d")
            lbl_delta.pack(anchor="w", padx=(46, 0), pady=(2, 0))

            self._kpi_refs[key] = (lbl_val, lbl_delta)

    def _build_content_grid(self, parent):
        grid = tk.Frame(parent, bg="#f4f7fb")
        grid.pack(fill="both", expand=True)
        grid.columnconfigure(0, weight=0)
        grid.columnconfigure(1, weight=3)
        grid.columnconfigure(2, weight=2)
        grid.rowconfigure(0, weight=1)
        grid.rowconfigure(1, weight=1)

        # Left Report Types panel spanning both rows
        rep_panel = tk.Frame(grid, bg="#ffffff", width=190, highlightthickness=1, highlightbackground="#e2e8f0")
        rep_panel.grid(row=0, column=0, rowspan=2, sticky="nsw", padx=(0, 10))
        rep_panel.grid_propagate(False)

        rep_hdr = tk.Frame(rep_panel, bg="#ffffff", padx=12, pady=10)
        rep_hdr.pack(fill="x")
        tk.Label(rep_hdr, text="📚  Report Types", font=("Segoe UI", 10, "bold"), bg="#ffffff", fg="#0f172a").pack(anchor="w")

        for icon, name in self.REPORT_TYPES:
            sel = name == self.active_report
            btn = tk.Button(
                rep_panel,
                text=f"  {icon}  {name}",
                font=("Segoe UI", 9, "bold" if sel else "normal"),
                bg="#e0ecff" if sel else "#ffffff",
                fg="#1d6fe8" if sel else "#334155",
                activebackground="#eff6ff",
                activeforeground="#1d6fe8",
                anchor="w",
                bd=0,
                padx=10,
                pady=9,
                cursor="hand2",
                command=lambda r=name: self._select_report_type(r),
            )
            btn.pack(fill="x", padx=6, pady=2)
            self._rep_btns[name] = btn

        # Top-Middle: Sales Overview chart card
        trend_card = tk.Frame(grid, bg="#ffffff", highlightthickness=1, highlightbackground="#e2e8f0", padx=14, pady=10)
        trend_card.grid(row=0, column=1, sticky="nsew", padx=(0, 10), pady=(0, 10))

        t_top = tk.Frame(trend_card, bg="#ffffff")
        t_top.pack(fill="x", pady=(0, 6))
        tk.Label(t_top, text="📈  Sales Overview", font=("Segoe UI", 10, "bold"), bg="#ffffff", fg="#0f172a").pack(side="left")

        p_wrap = tk.Frame(t_top, bg="#f1f5f9", padx=2, pady=2)
        p_wrap.pack(side="right")
        for p_name in ["This Month", "Last Month", "Custom"]:
            active = p_name == self.active_period
            pb = tk.Button(
                p_wrap,
                text=f"{p_name} ▾" if p_name == "Custom" else p_name,
                font=("Segoe UI", 8, "bold"),
                bg="#1d6fe8" if active else "#f1f5f9",
                fg="#ffffff" if active else "#334155",
                bd=0,
                padx=8,
                pady=3,
                cursor="hand2",
                command=lambda per=p_name: self._select_period(per),
            )
            pb.pack(side="left", padx=1)
            self._period_btns[p_name] = pb

        self._trend_canvas = tk.Canvas(trend_card, bg="#ffffff", height=175, highlightthickness=0)
        self._trend_canvas.pack(fill="both", expand=True)
        self._trend_canvas.bind("<Configure>", lambda e: self._redraw_trend_chart())

        # Top-Right: Product Category Distribution donut card
        cat_card = tk.Frame(grid, bg="#ffffff", highlightthickness=1, highlightbackground="#e2e8f0", padx=14, pady=10)
        cat_card.grid(row=0, column=2, sticky="nsew", pady=(0, 10))

        tk.Label(cat_card, text="◔  Product Category Distribution", font=("Segoe UI", 10, "bold"), bg="#ffffff", fg="#0f172a").pack(anchor="w", pady=(0, 6))
        self._donut_canvas = tk.Canvas(cat_card, bg="#ffffff", height=175, highlightthickness=0)
        self._donut_canvas.pack(fill="both", expand=True)
        self._donut_canvas.bind("<Configure>", lambda e: self._redraw_donut_chart())

        # Bottom Span (Cols 1 & 2): Recent Transactions table card
        tx_card = tk.Frame(grid, bg="#ffffff", highlightthickness=1, highlightbackground="#e2e8f0", padx=14, pady=10)
        tx_card.grid(row=1, column=1, columnspan=2, sticky="nsew")

        tx_hdr = tk.Frame(tx_card, bg="#ffffff")
        tx_hdr.pack(fill="x", pady=(0, 6))
        tk.Label(tx_hdr, text="📋  Recent Transactions", font=("Segoe UI", 10, "bold"), bg="#ffffff", fg="#0f172a").pack(side="left")

        tk.Button(
            tx_hdr,
            text="View All  →",
            font=("Segoe UI", 8, "bold"),
            bg="#eff6ff",
            fg="#1d6fe8",
            bd=0,
            padx=10,
            pady=4,
            cursor="hand2",
            command=lambda: self._nav_module("Sales"),
        ).pack(side="right")

        cols_frame = tk.Frame(tx_card, bg="#f8fafc", pady=5)
        cols_frame.pack(fill="x")
        headers = ["Date", "Type", "Invoice No.", "Customer / Supplier", "Total Amount", "Status", "Action"]
        widths = [14, 12, 14, 24, 14, 13, 8]
        for h, w in zip(headers, widths):
            tk.Label(cols_frame, text=h, font=("Segoe UI", 8, "bold"), bg="#f8fafc", fg="#475569", width=w, anchor="w").pack(side="left", padx=2)

        self._tx_body = tk.Frame(tx_card, bg="#ffffff")
        self._tx_body.pack(fill="both", expand=True)

    def _select_report_type(self, name):
        self.active_report = name
        for k, btn in self._rep_btns.items():
            sel = k == name
            btn.config(
                bg="#e0ecff" if sel else "#ffffff",
                fg="#1d6fe8" if sel else "#334155",
                font=("Segoe UI", 9, "bold" if sel else "normal"),
            )
        self.refresh_reports()

    def _select_period(self, period):
        self.active_period = period
        for k, btn in self._period_btns.items():
            sel = k == period
            btn.config(
                bg="#1d6fe8" if sel else "#f1f5f9",
                fg="#ffffff" if sel else "#334155",
            )
        self.refresh_reports()

    def refresh_reports(self):
        self._current_data = load_reports_summary(
            date_range=self.v_date_range.get(),
            period=self.active_period,
            report_type=self.active_report,
        )
        d = self._current_data

        v_s, d_s = self._kpi_refs["sales"]
        v_s.config(text=f"₹ {d['total_sales']:,.0f}")
        d_s.config(text=f"↑ {d['sales_delta']}")

        v_p, d_p = self._kpi_refs["purchases"]
        v_p.config(text=f"₹ {d['total_purchases']:,.0f}")
        d_p.config(text=f"↑ {d['purchases_delta']}")

        v_pr, d_pr = self._kpi_refs["profit"]
        v_pr.config(text=f"₹ {d['net_profit']:,.0f}")
        d_pr.config(text=f"↑ {d['profit_delta']}")

        v_so, d_so = self._kpi_refs["sold"]
        v_so.config(text=f"{d['total_sold']:,}")
        d_so.config(text=f"↑ {d['sold_delta']}")

        self._redraw_trend_chart()
        self._redraw_donut_chart()
        self._redraw_transactions()

    def _redraw_trend_chart(self):
        c = self._trend_canvas
        if not c or not c.winfo_exists():
            return
        c.delete("all")
        w = max(240, c.winfo_width())
        h = max(130, c.winfo_height())

        pad_l, pad_r, pad_t, pad_b = 36, 14, 12, 24
        plot_w = max(60, w - pad_l - pad_r)
        plot_h = max(50, h - pad_t - pad_b)

        for y_val, y_lbl in [(0, "0"), (10, "10k"), (20, "20k"), (30, "30k"), (40, "40k")]:
            yy = pad_t + plot_h - (y_val / 40.0) * plot_h
            c.create_line(pad_l, yy, w - pad_r, yy, fill="#e2e8f0", dash=(2, 2))
            c.create_text(pad_l - 8, yy, text=y_lbl, font=("Segoe UI", 7), fill="#64748b", anchor="e")

        pts = getattr(self, "_current_data", {}).get("trend_points", [12, 16, 20, 19, 25, 25, 27, 26, 31, 31.5, 38])
        coords = []
        n = max(1, len(pts) - 1)
        for idx, val in enumerate(pts):
            x = pad_l + (idx / n) * plot_w
            clamped = max(0.0, min(40.0, float(val)))
            y = pad_t + plot_h - (clamped / 40.0) * plot_h
            coords.append((x, y))

        if len(coords) >= 2:
            poly = [(pad_l, pad_t + plot_h)] + coords + [(coords[-1][0], pad_t + plot_h)]
            c.create_polygon(poly, fill="#dbeafe", outline="")
            flat = [coord for pair in coords for coord in pair]
            c.create_line(flat, fill="#1d6fe8", width=2, smooth=True)

        for x, y in coords:
            c.create_oval(x - 3.5, y - 3.5, x + 3.5, y + 3.5, fill="#1d6fe8", outline="#ffffff", width=1.5)

        x_labels = getattr(self, "_current_data", {}).get("trend_labels", [])
        if x_labels:
            m = max(1, len(x_labels) - 1)
            for idx, lbl in enumerate(x_labels):
                if lbl:
                    xx = pad_l + (idx / m) * plot_w
                    c.create_text(xx, h - 9, text=lbl, font=("Segoe UI", 7), fill="#64748b")

    def _redraw_donut_chart(self):
        c = self._donut_canvas
        if not c or not c.winfo_exists():
            return
        c.delete("all")
        w = max(200, c.winfo_width())
        h = max(130, c.winfo_height())

        cats = getattr(self, "_current_data", {}).get("categories", [])
        size = min(h - 14, int(w * 0.48), 135)
        size = max(72, size)
        cx = 12 + size // 2
        cy = h // 2
        r_out = size // 2
        r_in = int(r_out * 0.62)

        start = 0.0
        for _, pct, col in cats:
            extent = (pct / 100.0) * 360.0
            c.create_arc(cx - r_out, cy - r_out, cx + r_out, cy + r_out, start=start, extent=extent, fill=col, outline="#ffffff", width=1.5)
            start += extent

        c.create_oval(cx - r_in, cy - r_in, cx + r_in, cy + r_in, fill="#ffffff", outline="")
        c.create_text(cx, cy - 6, text="42%", font=("Segoe UI", 12, "bold"), fill="#0f172a")
        c.create_text(cx, cy + 9, text="Analgesics", font=("Segoe UI", 7), fill="#64748b")

        leg_x = cx + r_out + 18
        leg_y = max(18, cy - (len(cats) * 14))
        for idx, (name, pct, col) in enumerate(cats):
            yy = leg_y + idx * 28
            c.create_oval(leg_x, yy - 4, leg_x + 8, yy + 4, fill=col, outline="")
            c.create_text(leg_x + 14, yy, text=name, font=("Segoe UI", 8), fill="#334155", anchor="w")
            c.create_text(w - 8, yy, text=f"{pct}%", font=("Segoe UI", 8, "bold"), fill="#0f172a", anchor="e")

    def _redraw_transactions(self):
        for w in self._tx_body.winfo_children():
            w.destroy()

        txs = getattr(self, "_current_data", {}).get("transactions", [])
        widths = [14, 12, 14, 24, 14, 13, 8]

        for dt, typ, inv, party, amt, status in txs:
            row = tk.Frame(self._tx_body, bg="#ffffff", pady=4)
            row.pack(fill="x")
            tk.Frame(self._tx_body, bg="#f1f5f9", height=1).pack(fill="x")

            t_icon = "🛒" if typ == "Sale" else "📄"
            t_col = "#16a34a" if typ == "Sale" else "#1d6fe8"
            st_bg = "#dcfce7" if status == "Completed" else "#dbeafe"
            st_fg = "#15803d" if status == "Completed" else "#1d4ed8"

            tk.Label(row, text=dt, font=("Segoe UI", 8), bg="#ffffff", fg="#334155", width=widths[0], anchor="w").pack(side="left", padx=2)
            tk.Label(row, text=f"{t_icon} {typ}", font=("Segoe UI", 8, "bold"), bg="#ffffff", fg=t_col, width=widths[1], anchor="w").pack(side="left", padx=2)
            tk.Label(row, text=inv, font=("Segoe UI", 8), bg="#ffffff", fg="#0f172a", width=widths[2], anchor="w").pack(side="left", padx=2)
            tk.Label(row, text=party, font=("Segoe UI", 8), bg="#ffffff", fg="#334155", width=widths[3], anchor="w").pack(side="left", padx=2)
            tk.Label(row, text=amt, font=("Segoe UI", 8, "bold"), bg="#ffffff", fg="#0f172a", width=widths[4], anchor="w").pack(side="left", padx=2)

            badge = tk.Label(row, text=status, font=("Segoe UI", 7, "bold"), bg=st_bg, fg=st_fg, padx=8, pady=2)
            badge.pack(side="left", padx=6)

            eye_btn = tk.Button(
                row,
                text="👁",
                font=("Segoe UI", 8),
                bg="#eff6ff",
                fg="#1d6fe8",
                bd=0,
                padx=6,
                pady=1,
                cursor="hand2",
                command=lambda r=(dt, typ, inv, party, amt, status): messagebox.showinfo("Transaction Details", "\n".join(r), parent=self),
            )
            eye_btn.pack(side="right", padx=6)

    def _export_report(self):
        path = filedialog.asksaveasfilename(
            parent=self,
            defaultextension=".csv",
            filetypes=[("CSV File", "*.csv")],
            initialfile=f"pharmaflow_{self.active_report.lower().replace(' ', '_')}_{datetime.now().strftime('%Y%m%d')}.csv",
        )
        if not path:
            return
        txs = getattr(self, "_current_data", {}).get("transactions", [])
        with open(path, "w", encoding="utf-8") as f:
            f.write("Date,Type,Invoice No,Customer / Supplier,Total Amount,Status\n")
            for r in txs:
                f.write(",".join(f'"{x}"' for x in r) + "\n")
        messagebox.showinfo("Export Complete", f"Report exported to:\n{path}", parent=self)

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


def render_reports_module(viewport, card_bg="#ffffff", text_muted="#64748b", theme=None, on_navigate=None, on_logout=None):
    for w in viewport.winfo_children():
        w.destroy()
    page = ReportsPage(viewport, on_navigate=on_navigate, on_logout=on_logout, embedded=True)
    page.pack(fill="both", expand=True)
    return page


if __name__ == "__main__":
    root = tk.Tk()
    root.title("PharmaFlow IMS - Reports")
    root.geometry("1380x820")
    root.minsize(1100, 680)
    app = ReportsPage(root, embedded=False)
    app.pack(fill="both", expand=True)
    root.mainloop()

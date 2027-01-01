# dashboard.py
import os
import re
import sqlite3
import tkinter as tk
from tkinter import ttk

try:
    from PIL import Image, ImageEnhance, ImageTk
    HAS_PIL = True
except Exception:
    HAS_PIL = False

try:
    from database import DB_PATH, fetch_dashboard_metrics, get_db_connection, self_heal_database
except Exception:
    DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pharmaflow.db")
    fetch_dashboard_metrics = lambda: {}
    get_db_connection = lambda run_heal=False: None
    self_heal_database = lambda: None

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_BG_CANDIDATES = [
    os.path.join(BASE_DIR, "assets", "pharmacy_bg.png"),
    os.path.join(BASE_DIR, "assets", "dashboard_bg.png"),
    os.path.join(BASE_DIR, "assets", "pharmacy_bg.jpg"),
    os.path.join(BASE_DIR, "assets", "pharmacy_bg.jpeg"),
    os.path.join(BASE_DIR, "assets", "pharmacy_bg.webp"),
    os.path.join(BASE_DIR, "pharmacy_bg.png"),
    os.path.join(BASE_DIR, "pharmacy_bg.jpg"),
]
IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".webp", ".bmp")


def _resolve_bg_image_path(bg_image_path=None):
    if bg_image_path and os.path.exists(bg_image_path):
        return bg_image_path
    for p in DEFAULT_BG_CANDIDATES:
        if os.path.exists(p):
            return p
    assets_dir = os.path.join(BASE_DIR, "assets")
    if os.path.isdir(assets_dir):
        for fname in sorted(os.listdir(assets_dir)):
            if fname.lower().endswith(IMAGE_EXTENSIONS):
                return os.path.join(assets_dir, fname)
    return None


def _build_canvas_bg_photo(img_path, width, height):
    if not HAS_PIL or not img_path or width < 10 or height < 10:
        return None
    try:
        im = Image.open(img_path).convert("RGBA")
        src_w, src_h = im.size
        scale = max(width / src_w, height / src_h)
        new_w = max(1, int(src_w * scale))
        new_h = max(1, int(src_h * scale))
        im = im.resize((new_w, new_h), Image.Resampling.LANCZOS)
        left = max(0, (new_w - width) // 2)
        top = max(0, (new_h - height) // 2)
        im = im.crop((left, top, left + width, top + height))

        im = ImageEnhance.Contrast(im).enhance(1.06)
        im = ImageEnhance.Color(im).enhance(1.1)
        wash = Image.new("RGBA", (width, height), (235, 244, 255, 70))
        blended = Image.alpha_composite(im, wash).convert("RGB")
        return ImageTk.PhotoImage(blended)
    except Exception:
        return None


def _parse_int(val, default=0):
    if val is None:
        return default
    if isinstance(val, (int, float)):
        return int(val)
    cleaned = re.sub(r"[^0-9.-]", "", str(val))
    if not cleaned or cleaned in ("-", ".", "-."):
        return default
    try:
        return int(float(cleaned))
    except ValueError:
        return default


def _parse_float(val, default=0.0):
    if val is None:
        return default
    if isinstance(val, (int, float)):
        return float(val)
    cleaned = re.sub(r"[^0-9.-]", "", str(val))
    if not cleaned or cleaned in ("-", ".", "-."):
        return default
    try:
        return float(cleaned)
    except ValueError:
        return default


def _fmt_compact(curr, amount):
    amt = float(amount or 0.0)
    if abs(amt) >= 100000:
        return f"{curr}{amt / 100000:.1f}L"
    if abs(amt) >= 1000:
        return f"{curr}{amt / 1000:.1f}k"
    return f"{curr}{amt:.0f}"


def _open_db():
    try:
        self_heal_database()
    except Exception:
        pass

    try:
        conn = get_db_connection()
        if conn is not None:
            conn.row_factory = sqlite3.Row
            return conn
    except Exception:
        pass

    if os.path.exists(DB_PATH):
        try:
            conn = sqlite3.connect(DB_PATH)
            conn.row_factory = sqlite3.Row
            return conn
        except Exception:
            pass
    return None


def _table_columns(cur, table_name):
    try:
        cur.execute(f"PRAGMA table_info({table_name})")
        return {row[1] for row in cur.fetchall()}
    except sqlite3.Error:
        return set()


def _table_exists(cur, table_name):
    try:
        cur.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=? LIMIT 1",
            (table_name,),
        )
        return cur.fetchone() is not None
    except sqlite3.Error:
        return False


def _load_live_dashboard_state():
    state = {
        "products": 0,
        "categories": 0,
        "customers": 0,
        "suppliers": 0,
        "purchases_count": 0,
        "sales_count": 0,
        "sales_total": 0.0,
        "purchases_total": 0.0,
        "low_stock_count": 0,
        "total_stock_units": 0,
        "threshold": 5,
        "currency": "₹",
        "daily_series": [],
        "category_breakdown": [],
        "transactions": [],
    }

    conn = _open_db()
    if not conn:
        try:
            base = fetch_dashboard_metrics() or {}
            state["products"] = _parse_int(base.get("products", 0), 0)
            state["categories"] = _parse_int(base.get("categories", 0), 0)
            state["customers"] = _parse_int(base.get("customers", 0), 0)
            state["suppliers"] = _parse_int(base.get("suppliers", 0), 0)
            state["purchases_count"] = _parse_int(base.get("purchases_count", 0), 0)
            state["sales_count"] = _parse_int(base.get("sales_count", 0), 0)
            state["sales_total"] = _parse_float(base.get("sales", 0.0), 0.0)
            state["purchases_total"] = _parse_float(base.get("purchases", 0.0), 0.0)
            state["low_stock_count"] = _parse_int(base.get("low_stock", 0), 0)
        except Exception:
            pass
        return state

    try:
        cur = conn.cursor()

        def scalar(sql, params=(), default=0):
            try:
                cur.execute(sql, params)
                row = cur.fetchone()
                return default if (row is None or row[0] is None) else row[0]
            except sqlite3.Error:
                return default

        if _table_exists(cur, "app_settings") and "id" in _table_columns(cur, "app_settings"):
            try:
                cur.execute("SELECT * FROM app_settings WHERE id = 1")
                srow = cur.fetchone()
                if srow:
                    keys = srow.keys()
                    if "low_stock_threshold" in keys and srow["low_stock_threshold"] is not None:
                        state["threshold"] = max(1, _parse_int(srow["low_stock_threshold"], 5))
                    if "currency" in keys and srow["currency"]:
                        state["currency"] = str(srow["currency"]).split()[0]
            except sqlite3.Error:
                pass

        if _table_exists(cur, "products"):
            state["products"] = _parse_int(scalar("SELECT COUNT(*) FROM products", default=0), 0)
        if _table_exists(cur, "categories"):
            state["categories"] = _parse_int(scalar("SELECT COUNT(*) FROM categories", default=0), 0)
        if _table_exists(cur, "customers"):
            state["customers"] = _parse_int(scalar("SELECT COUNT(*) FROM customers", default=0), 0)
        if _table_exists(cur, "suppliers"):
            state["suppliers"] = _parse_int(scalar("SELECT COUNT(*) FROM suppliers", default=0), 0)

        ph_cols = _table_columns(cur, "purchase_header")
        if _table_exists(cur, "purchase_header"):
            state["purchases_count"] = _parse_int(scalar("SELECT COUNT(*) FROM purchase_header", default=0), 0)
            if "total_amount" in ph_cols:
                state["purchases_total"] = _parse_float(
                    scalar("SELECT COALESCE(SUM(total_amount), 0) FROM purchase_header", default=0.0),
                    0.0,
                )

        sh_cols = _table_columns(cur, "sales_header")
        if _table_exists(cur, "sales_header"):
            state["sales_count"] = _parse_int(scalar("SELECT COUNT(*) FROM sales_header", default=0), 0)
            if "total_amount" in sh_cols:
                state["sales_total"] = _parse_float(
                    scalar("SELECT COALESCE(SUM(total_amount), 0) FROM sales_header", default=0.0),
                    0.0,
                )

        p_cols = _table_columns(cur, "products")
        if "stock_qty" in p_cols:
            state["total_stock_units"] = _parse_int(
                scalar("SELECT COALESCE(SUM(MAX(0, COALESCE(stock_qty, 0))), 0) FROM products", default=0),
                0,
            )
            state["low_stock_count"] = _parse_int(
                scalar(
                    "SELECT COUNT(*) FROM products WHERE MAX(0, COALESCE(stock_qty, 0)) <= ?",
                    (state["threshold"],),
                    default=0,
                ),
                0,
            )

        daily_map = {}
        if {"sale_date", "total_amount"}.issubset(sh_cols):
            try:
                cur.execute("SELECT sale_date, COALESCE(SUM(total_amount), 0) AS amt FROM sales_header GROUP BY sale_date")
                for r in cur.fetchall():
                    d_key = str(r["sale_date"] or "Today").strip()[:12]
                    daily_map.setdefault(d_key, {"sales": 0.0, "purchases": 0.0})
                    daily_map[d_key]["sales"] += _parse_float(r["amt"], 0.0)
            except sqlite3.Error:
                pass

        if {"purchase_date", "total_amount"}.issubset(ph_cols):
            try:
                cur.execute(
                    "SELECT purchase_date, COALESCE(SUM(total_amount), 0) AS amt FROM purchase_header GROUP BY purchase_date"
                )
                for r in cur.fetchall():
                    d_key = str(r["purchase_date"] or "Today").strip()[:12]
                    daily_map.setdefault(d_key, {"sales": 0.0, "purchases": 0.0})
                    daily_map[d_key]["purchases"] += _parse_float(r["amt"], 0.0)
            except sqlite3.Error:
                pass

        if daily_map:
            sorted_days = list(daily_map.keys())[-7:]
            state["daily_series"] = [(d, daily_map[d]["sales"], daily_map[d]["purchases"]) for d in sorted_days]

        palette = ["#2563eb", "#10b981", "#f59e0b", "#8b5cf6", "#ec4899"]
        cats = []
        qty_expr = "COALESCE(SUM(MAX(0, COALESCE(p.stock_qty, 0))), 0)" if "stock_qty" in p_cols else "COUNT(*)"
        total_u = max(1, state["total_stock_units"])

        try:
            if "category_name" in p_cols:
                cur.execute(f"""
                    SELECT COALESCE(NULLIF(TRIM(p.category_name), ''), 'Tablets') AS label,
                           {qty_expr} AS sqty,
                           COUNT(*) AS sku_cnt
                    FROM products p
                    GROUP BY label
                    ORDER BY sqty DESC, label ASC
                    LIMIT 5
                """)
            elif "product_name" in p_cols:
                cur.execute(f"""
                    SELECT COALESCE(NULLIF(TRIM(p.product_name), ''), 'Item') AS label,
                           {qty_expr} AS sqty,
                           1 AS sku_cnt
                    FROM products p
                    GROUP BY p.product_id
                    ORDER BY sqty DESC, label ASC
                    LIMIT 5
                """)
            else:
                cur.execute("SELECT 1 LIMIT 0")

            for idx, r in enumerate(cur.fetchall()):
                u_val = _parse_int(r["sqty"], 0)
                sku_val = _parse_int(r["sku_cnt"], 1)
                pct = (u_val / total_u) * 100.0 if state["total_stock_units"] > 0 else 0.0
                cats.append(
                    {
                        "label": str(r["label"]),
                        "units": u_val,
                        "skus": sku_val,
                        "pct": pct,
                        "color": palette[idx % len(palette)],
                    }
                )
        except sqlite3.Error:
            pass

        state["category_breakdown"] = cats

        tx_rows = []
        if _table_exists(cur, "sales_header") and {"sale_id", "sale_date", "total_amount"}.issubset(sh_cols):
            inv_expr = (
                "COALESCE(NULLIF(TRIM(s.invoice_no), ''), 'INV-' || s.sale_id)"
                if "invoice_no" in sh_cols
                else "'INV-' || s.sale_id"
            )
            has_cust = _table_exists(cur, "customers")
            cust_cols = _table_columns(cur, "customers") if has_cust else set()
            if "customer_name" in sh_cols and has_cust and "name" in cust_cols:
                cust_expr = "COALESCE(NULLIF(TRIM(s.customer_name), ''), NULLIF(TRIM(c.name), ''), 'Walk-in Customer')"
            elif "customer_name" in sh_cols:
                cust_expr = "COALESCE(NULLIF(TRIM(s.customer_name), ''), 'Walk-in Customer')"
            elif has_cust and "name" in cust_cols:
                cust_expr = "COALESCE(NULLIF(TRIM(c.name), ''), 'Walk-in Customer')"
            else:
                cust_expr = "'Walk-in Customer'"

            join_cust = (
                "LEFT JOIN customers c ON CAST(s.customer_id AS TEXT) = CAST(c.customer_id AS TEXT)"
                if ("customer_id" in sh_cols and has_cust and "customer_id" in cust_cols)
                else ""
            )
            try:
                cur.execute(f"""
                    SELECT {inv_expr} AS tx_id,
                           'Sales' AS tx_type,
                           {cust_expr} AS party,
                           s.sale_date AS tx_date,
                           s.total_amount AS amount,
                           s.sale_id AS sort_key
                    FROM sales_header s
                    {join_cust}
                """)
                for r in cur.fetchall():
                    tx_rows.append(
                        (
                            _parse_int(r["sort_key"], 0),
                            r["tx_id"],
                            r["tx_type"],
                            r["party"],
                            r["tx_date"],
                            _parse_float(r["amount"], 0.0),
                            "Completed",
                        )
                    )
            except sqlite3.Error:
                pass

        if _table_exists(cur, "purchase_header") and {"purchase_id", "purchase_date", "total_amount"}.issubset(ph_cols):
            po_expr = (
                "COALESCE(NULLIF(TRIM(p.po_number), ''), 'PUR-' || p.purchase_id)"
                if "po_number" in ph_cols
                else "'PUR-' || p.purchase_id"
            )
            has_supp = _table_exists(cur, "suppliers")
            supp_cols = _table_columns(cur, "suppliers") if has_supp else set()
            if "supplier_name" in ph_cols and has_supp and "supplier_name" in supp_cols:
                supp_expr = "COALESCE(NULLIF(TRIM(p.supplier_name), ''), NULLIF(TRIM(su.supplier_name), ''), 'Supplier')"
            elif "supplier_name" in ph_cols:
                supp_expr = "COALESCE(NULLIF(TRIM(p.supplier_name), ''), 'Supplier')"
            elif has_supp and "supplier_name" in supp_cols:
                supp_expr = "COALESCE(NULLIF(TRIM(su.supplier_name), ''), 'Supplier')"
            else:
                supp_expr = "'Supplier'"

            join_supp = (
                "LEFT JOIN suppliers su ON p.supplier_id = su.supplier_id"
                if ("supplier_id" in ph_cols and has_supp and "supplier_id" in supp_cols)
                else ""
            )
            status_expr = "COALESCE(NULLIF(TRIM(p.status), ''), 'Received')" if "status" in ph_cols else "'Received'"
            try:
                cur.execute(f"""
                    SELECT {po_expr} AS tx_id,
                           'Purchase' AS tx_type,
                           {supp_expr} AS party,
                           p.purchase_date AS tx_date,
                           p.total_amount AS amount,
                           {status_expr} AS tx_status,
                           p.purchase_id AS sort_key
                    FROM purchase_header p
                    {join_supp}
                """)
                for r in cur.fetchall():
                    tx_rows.append(
                        (
                            _parse_int(r["sort_key"], 0),
                            r["tx_id"],
                            r["tx_type"],
                            r["party"],
                            r["tx_date"],
                            _parse_float(r["amount"], 0.0),
                            r["tx_status"],
                        )
                    )
            except sqlite3.Error:
                pass

        tx_rows.sort(key=lambda x: x[0], reverse=True)
        state["transactions"] = [
            (tx_id, tx_type, party, tx_date, f"{state['currency']} {amt:,.2f}", status)
            for _, tx_id, tx_type, party, tx_date, amt, status in tx_rows[:8]
        ]
    finally:
        try:
            conn.close()
        except Exception:
            pass

    return state


def render_dashboard_view(viewport, card_bg="#ffffff", text_muted="#64748b", on_navigate=None, bg_image_path=None):
    for widget in viewport.winfo_children():
        widget.destroy()

    surface_bg = "#eef4ff"
    resolved_bg = _resolve_bg_image_path(bg_image_path)

    container = tk.Frame(viewport, bg=surface_bg)
    container.pack(fill="both", expand=True)

    canvas = tk.Canvas(container, bg=surface_bg, highlightthickness=0, bd=0)
    scrollbar = ttk.Scrollbar(container, orient="vertical", command=canvas.yview)
    canvas.configure(yscrollcommand=scrollbar.set)

    canvas.pack(side="left", fill="both", expand=True)
    scrollbar.pack(side="right", fill="y")

    state = _load_live_dashboard_state()
    curr = state["currency"]

    style = ttk.Style()
    try:
        style.theme_use("clam")
    except Exception:
        pass
    style.configure(
        "Dash.Treeview",
        background="#ffffff",
        foreground="#0f172a",
        rowheight=28,
        fieldbackground="#ffffff",
        borderwidth=0,
        font=("Segoe UI", 9),
    )
    style.configure(
        "Dash.Treeview.Heading",
        background="#f1f5f9",
        foreground="#334155",
        relief="flat",
        font=("Segoe UI", 9, "bold"),
    )
    style.map("Dash.Treeview", background=[("selected", "#dbeafe")], foreground=[("selected", "#0f172a")])

    # 1. Header Banner
    header_box = tk.Frame(canvas, bg="#ffffff", bd=0, relief="flat", highlightthickness=1, highlightbackground="#cbd5e1")
    header_inner = tk.Frame(header_box, bg="#ffffff")
    header_inner.pack(fill="both", expand=True, padx=20, pady=12)

    title_frame = tk.Frame(header_inner, bg="#ffffff")
    title_frame.pack(side="left", fill="x", expand=True)

    tk.Label(title_frame, text="Dashboard", font=("Segoe UI", 20, "bold"), bg="#ffffff", fg="#0f172a").pack(anchor="w")
    tk.Label(
        title_frame,
        text="Live pharmacy operations summary across Stock, Products, Customers, Suppliers, Purchases & Sales.",
        font=("Segoe UI", 9),
        bg="#ffffff",
        fg="#475569",
    ).pack(anchor="w")

    right_hdr_box = tk.Frame(header_inner, bg="#ffffff")
    right_hdr_box.pack(side="right")

    tk.Button(
        right_hdr_box,
        text="↻  Refresh Data",
        font=("Segoe UI", 9, "bold"),
        bg="#f8fafc",
        fg="#0f172a",
        bd=0,
        highlightthickness=1,
        highlightbackground="#cbd5e1",
        relief="flat",
        cursor="hand2",
        padx=12,
        pady=6,
        command=lambda: render_dashboard_view(
            viewport, card_bg, text_muted, on_navigate=on_navigate, bg_image_path=bg_image_path
        ),
    ).pack(side="left", padx=(0, 8))

    badge_frame = tk.Frame(right_hdr_box, bg="#dcfce7", highlightthickness=1, highlightbackground="#86efac")
    badge_frame.pack(side="left")
    tk.Label(
        badge_frame, text="● Live Module Sync", font=("Segoe UI", 9, "bold"), bg="#dcfce7", fg="#166534", padx=10, pady=2
    ).pack(side="top")
    tk.Label(
        badge_frame, text=f"Low Stock ≤ {state['threshold']} units", font=("Segoe UI", 7, "bold"), bg="#dcfce7", fg="#15803d"
    ).pack(side="bottom", pady=(0, 2))

    # 2. Metric Cards Row
    cards_frame = tk.Frame(canvas, bg=surface_bg)
    for col_i in range(6):
        cards_frame.columnconfigure(col_i, weight=1, uniform="dcard")

    metrics = [
        ("Total Stock", f"{state['total_stock_units']:,}", f"📦 {state['products']} SKUs", "Stock", True),
        ("Customers", f"{state['customers']:,}", "↗ Active Buyers", "Customers", False),
        ("Suppliers", f"{state['suppliers']:,}", "↗ Verified Vendors", "Suppliers", False),
        ("Purchases", f"{state['purchases_count']:,}", f"↗ {curr} {state['purchases_total']:,.2f}", "Purchases", False),
        ("Sales", f"{state['sales_count']:,}", f"↗ {curr} {state['sales_total']:,.2f}", "Sales", False),
        ("Low Stock", f"{state['low_stock_count']:,}", f"🔴 ≤ {state['threshold']} units", "Stock", False),
    ]

    accent_map = {
        "Customers": "#10b981",
        "Suppliers": "#8b5cf6",
        "Purchases": "#0ea5e9",
        "Sales": "#2563eb",
        "Low Stock": "#dc2626",
    }

    for idx, (title, val, sub, target_mod, featured) in enumerate(metrics):
        if featured:
            c_bg = "#2563eb"
            fg_main = "#ffffff"
            fg_title = "#dbeafe"
            fg_sub = "#bfdbfe"
            b_col = "#1d4ed8"
            mini_col = "#93c5fd"
        else:
            c_bg = "#ffffff"
            fg_main = "#0f172a"
            fg_title = "#475569"
            fg_sub = accent_map.get(title, "#0284c7")
            b_col = "#cbd5e1"
            mini_col = fg_sub

        card = tk.Frame(
            cards_frame,
            bg=c_bg,
            bd=0,
            relief="flat",
            highlightthickness=1,
            highlightbackground=b_col,
            cursor="hand2",
        )
        card.grid(
            row=0,
            column=idx,
            sticky="nsew",
            padx=(0 if idx == 0 else 6, 0 if idx == len(metrics) - 1 else 6),
        )

        inner = tk.Frame(card, bg=c_bg)
        inner.pack(fill="both", expand=True, padx=11, pady=11)

        top_line = tk.Frame(inner, bg=c_bg)
        top_line.pack(fill="x")

        l1 = tk.Label(top_line, text=title, font=("Segoe UI", 8, "bold"), bg=c_bg, fg=fg_title)
        l1.pack(side="left", anchor="w")

        bars = tk.Canvas(top_line, width=28, height=14, bg=c_bg, highlightthickness=0, bd=0)
        bars.pack(side="right")
        for bi, bh in enumerate([4, 7, 10, 13]):
            x0 = bi * 7 + 1
            bars.create_rectangle(x0, 14 - bh, x0 + 4, 14, fill=mini_col, outline="")

        l2 = tk.Label(inner, text=val, font=("Segoe UI", 15, "bold"), bg=c_bg, fg=fg_main)
        l2.pack(anchor="w", pady=(4, 2))
        l3 = tk.Label(inner, text=sub, font=("Segoe UI", 8, "bold"), bg=c_bg, fg=fg_sub)
        l3.pack(anchor="w")

        if callable(on_navigate):
            for w in (card, inner, top_line, l1, bars, l2, l3):
                w.bind("<Button-1>", lambda e, m=target_mod: on_navigate(m))

    # 3. Analytics Row
    analytics_frame = tk.Frame(canvas, bg=surface_bg)
    analytics_frame.columnconfigure(0, weight=3, uniform="danal")
    analytics_frame.columnconfigure(1, weight=2, uniform="danal")

    # --- Sales vs Purchases (Colorful Area + Trend Line Chart) ---
    sales_card = tk.Frame(
        analytics_frame, bg="#ffffff", bd=0, relief="flat", highlightthickness=1, highlightbackground="#cbd5e1"
    )
    sales_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

    s_header = tk.Frame(sales_card, bg="#ffffff")
    s_header.pack(fill="x", padx=18, pady=(10, 4))
    tk.Label(s_header, text="📈  Sales vs Purchases Trend", font=("Segoe UI", 11, "bold"), bg="#ffffff", fg="#0f172a").pack(
        side="left"
    )

    leg_box = tk.Frame(s_header, bg="#ffffff")
    leg_box.pack(side="right")
    tk.Label(
        leg_box,
        text=f"● Sales: {curr} {state['sales_total']:,.2f}",
        font=("Segoe UI", 8, "bold"),
        bg="#eff6ff",
        fg="#1d4ed8",
        padx=8,
        pady=3,
    ).pack(side="left", padx=(0, 6))
    tk.Label(
        leg_box,
        text=f"● Purchases: {curr} {state['purchases_total']:,.2f}",
        font=("Segoe UI", 8, "bold"),
        bg="#ecfdf5",
        fg="#047857",
        padx=8,
        pady=3,
    ).pack(side="left")

    chart_canvas = tk.Canvas(sales_card, bg="#ffffff", height=168, highlightthickness=0, bd=0)
    chart_canvas.pack(fill="both", expand=True, padx=14, pady=(2, 4))

    s_footer = tk.Frame(sales_card, bg="#f8fafc", highlightthickness=1, highlightbackground="#e2e8f0")
    s_footer.pack(fill="x", padx=18, pady=(0, 10))
    net_flow = state["sales_total"] - state["purchases_total"]
    net_color = "#15803d" if net_flow >= 0 else "#b91c1c"
    tk.Label(
        s_footer,
        text=f"● {state['sales_count']} Sales Bills    ● {state['purchases_count']} Purchase Orders",
        font=("Segoe UI", 8, "bold"),
        bg="#f8fafc",
        fg="#475569",
        padx=10,
        pady=4,
    ).pack(side="left")
    tk.Label(
        s_footer,
        text=f"Net Balance: {curr} {net_flow:,.2f}",
        font=("Segoe UI", 8, "bold"),
        bg="#f8fafc",
        fg=net_color,
        padx=10,
        pady=4,
    ).pack(side="right")

    raw_series = state["daily_series"] if state["daily_series"] else [
        ("Sales", state["sales_total"], 0.0),
        ("Purchases", 0.0, state["purchases_total"]),
    ]
    # Ensure at least 3 points so the area/line curve has nice flow even with 1-2 dates
    if len(raw_series) == 1:
        d0, sv0, pv0 = raw_series[0]
        series = [("Prev", 0.0, 0.0), (d0, sv0, pv0), ("Current", sv0, pv0)]
    else:
        series = raw_series

    def _redraw_trend_chart(e=None):
        if not chart_canvas.winfo_exists():
            return
        chart_canvas.delete("all")
        cw = max(280, chart_canvas.winfo_width())
        max_val = max([100.0] + [max(s_v, p_v) for _, s_v, p_v in series])
        left_pad = 46
        right_pad = 16
        plot_top = 20
        plot_h = 112
        base_y = plot_top + plot_h

        # Soft horizontal band & gridlines
        chart_canvas.create_rectangle(left_pad, plot_top, cw - right_pad, base_y, fill="#fafcff", outline="")
        for frac in (0.0, 0.25, 0.5, 0.75, 1.0):
            gy = base_y - (frac * plot_h)
            chart_canvas.create_line(left_pad, gy, cw - right_pad, gy, fill="#e2e8f0" if frac == 0 else "#eef2f6", width=1)
            if frac in (0.0, 0.5, 1.0):
                lbl_val = _fmt_compact(curr, max_val * frac) if frac > 0 else f"{curr}0"
                chart_canvas.create_text(
                    left_pad - 6, gy, text=lbl_val, font=("Segoe UI", 7, "bold"), anchor="e", fill="#64748b"
                )

        n = len(series)
        usable_w = max(120, cw - left_pad - right_pad - 24)
        step = usable_w / max(1, n - 1) if n > 1 else usable_w

        s_pts = []
        p_pts = []
        for i, (label, s_v, p_v) in enumerate(series):
            x = (left_pad + 12 + (i * step)) if n > 1 else (left_pad + usable_w * 0.5)
            sy = base_y - ((s_v / max_val) * plot_h)
            py = base_y - ((p_v / max_val) * plot_h)
            s_pts.append((x, sy, s_v, label))
            p_pts.append((x, py, p_v, label))

            # Subtle vertical guide line per date
            chart_canvas.create_line(x, plot_top, x, base_y, fill="#f1f5f9", dash=(2, 3))
            short_lbl = str(label)[-10:] if len(str(label)) > 10 else str(label)
            chart_canvas.create_text(x, base_y + 13, text=short_lbl, font=("Segoe UI", 7, "bold"), fill="#475569")

        # Filled area polygons under Purchases and Sales lines
        if len(p_pts) >= 2:
            p_poly = [left_pad + 12, base_y]
            for x, py, _, _ in p_pts:
                p_poly.extend([x, py])
            p_poly.extend([p_pts[-1][0], base_y])
            chart_canvas.create_polygon(p_poly, fill="#d1fae5", outline="")

            p_line_coords = []
            for x, py, _, _ in p_pts:
                p_line_coords.extend([x, py])
            chart_canvas.create_line(p_line_coords, fill="#10b981", width=3, smooth=True)

        if len(s_pts) >= 2:
            s_poly = [left_pad + 12, base_y]
            for x, sy, _, _ in s_pts:
                s_poly.extend([x, sy])
            s_poly.extend([s_pts[-1][0], base_y])
            chart_canvas.create_polygon(s_poly, fill="#dbeafe", outline="")

            s_line_coords = []
            for x, sy, _, _ in s_pts:
                s_line_coords.extend([x, sy])
            chart_canvas.create_line(s_line_coords, fill="#2563eb", width=3, smooth=True)

        # Markers & value callouts
        marker_colors = ["#2563eb", "#8b5cf6", "#0ea5e9", "#f59e0b", "#10b981", "#ec4899", "#1d4ed8"]
        for idx, ((sx, sy, sv, _), (px, py, pv, _)) in enumerate(zip(s_pts, p_pts)):
            mc = marker_colors[idx % len(marker_colors)]
            chart_canvas.create_oval(px - 4, py - 4, px + 4, py + 4, fill="#10b981", outline="#ffffff", width=1.5)
            chart_canvas.create_oval(sx - 4, sy - 4, sx + 4, sy + 4, fill=mc, outline="#ffffff", width=1.5)

            if pv > 0:
                chart_canvas.create_text(
                    px, py - 9, text=_fmt_compact(curr, pv), font=("Segoe UI", 7, "bold"), fill="#047857"
                )
            if sv > 0:
                chart_canvas.create_text(
                    sx, sy - 9, text=_fmt_compact(curr, sv), font=("Segoe UI", 7, "bold"), fill="#1d4ed8"
                )

    chart_canvas.bind("<Configure>", _redraw_trend_chart)

    # --- Stock Distribution Card (Multi-Ring Radial + Breakdown) ---
    stock_card = tk.Frame(
        analytics_frame, bg="#ffffff", bd=0, relief="flat", highlightthickness=1, highlightbackground="#cbd5e1"
    )
    stock_card.grid(row=0, column=1, sticky="nsew", padx=(8, 0))

    st_header = tk.Frame(stock_card, bg="#ffffff")
    st_header.pack(fill="x", padx=18, pady=(10, 4))
    tk.Label(st_header, text="🎯  Stock Distribution", font=("Segoe UI", 11, "bold"), bg="#ffffff", fg="#0f172a").pack(
        side="left"
    )
    tk.Label(
        st_header,
        text=f"{state['products']} SKUs • {state['low_stock_count']} Low",
        font=("Segoe UI", 8, "bold"),
        bg="#f1f5f9",
        fg="#334155",
        padx=8,
        pady=2,
    ).pack(side="right")

    pie_canvas = tk.Canvas(stock_card, bg="#ffffff", height=198, highlightthickness=0, bd=0)
    pie_canvas.pack(fill="both", expand=True, padx=12, pady=(0, 8))

    cats_to_show = (
        state["category_breakdown"]
        if state["category_breakdown"]
        else [{"label": "No Stock Items", "units": 0, "skus": 0, "pct": 0.0, "color": "#2563eb"}]
    )

    def _redraw_stock_dist(e=None):
        if not pie_canvas.winfo_exists():
            return
        pie_canvas.delete("all")
        pw = max(240, pie_canvas.winfo_width())
        ph = max(180, pie_canvas.winfo_height())

        cx, cy = 62, max(88, ph // 2)
        r_outer = 44
        r_inner = 29

        # Base soft ring
        pie_canvas.create_oval(
            cx - r_outer, cy - r_outer, cx + r_outer, cy + r_outer, outline="#e2e8f0", width=r_outer - r_inner
        )

        total_u = sum(max(0, c["units"]) for c in cats_to_show)
        if len(cats_to_show) == 1 and total_u > 0:
            # Multi-color segmented ring for a single category so it doesn't look like a flat solid circle
            c0 = cats_to_show[0]
            pie_canvas.create_arc(
                cx - r_outer,
                cy - r_outer,
                cx + r_outer,
                cy + r_outer,
                start=90.0,
                extent=-240.0,
                style="arc",
                outline="#2563eb",
                width=r_outer - r_inner,
            )
            pie_canvas.create_arc(
                cx - r_outer,
                cy - r_outer,
                cx + r_outer,
                cy + r_outer,
                start=-150.0,
                extent=-75.0,
                style="arc",
                outline="#10b981",
                width=r_outer - r_inner,
            )
            pie_canvas.create_arc(
                cx - r_outer,
                cy - r_outer,
                cx + r_outer,
                cy + r_outer,
                start=-225.0,
                extent=-45.0,
                style="arc",
                outline="#8b5cf6",
                width=r_outer - r_inner,
            )
            # Inner decorative ring
            pie_canvas.create_oval(cx - 23, cy - 23, cx + 23, cy + 23, outline="#bfdbfe", width=2)
        elif total_u > 0:
            start_ang = 90.0
            for c in cats_to_show:
                u = max(0, c["units"])
                if u <= 0:
                    continue
                extent = (u / total_u) * 360.0
                pie_canvas.create_arc(
                    cx - r_outer,
                    cy - r_outer,
                    cx + r_outer,
                    cy + r_outer,
                    start=start_ang,
                    extent=-extent,
                    style="arc",
                    outline=c["color"],
                    width=r_outer - r_inner,
                )
                start_ang -= extent

        pie_canvas.create_text(cx, cy - 6, text=f"{state['total_stock_units']:,}", font=("Segoe UI", 10, "bold"), fill="#0f172a")
        pie_canvas.create_text(cx, cy + 9, text="Total Units", font=("Segoe UI", 7, "bold"), fill="#64748b")

        list_x = cx + r_outer + 18
        right_x = pw - 8
        y_row = 14
        row_h = max(32, int((ph - 20) / max(1, len(cats_to_show))))

        for c in cats_to_show:
            col = c["color"]
            lbl = str(c["label"])[:15]
            u_str = f"{c['units']:,} u"
            pct_str = f"{c['pct']:.0f}%"

            pie_canvas.create_oval(list_x, y_row + 3, list_x + 8, y_row + 11, fill=col, outline="")
            pie_canvas.create_text(list_x + 13, y_row + 7, text=lbl, font=("Segoe UI", 8, "bold"), anchor="w", fill="#1e293b")
            pie_canvas.create_text(
                right_x, y_row + 7, text=f"{u_str} ({pct_str})", font=("Segoe UI", 8, "bold"), anchor="e", fill="#0f172a"
            )

            bar_w = max(40, right_x - (list_x + 13))
            fill_w = max(2, int(bar_w * min(1.0, c["pct"] / 100.0))) if c["units"] > 0 else 0
            pie_canvas.create_rectangle(list_x + 13, y_row + 16, list_x + 13 + bar_w, y_row + 20, fill="#f1f5f9", outline="")
            if fill_w > 0:
                pie_canvas.create_rectangle(list_x + 13, y_row + 16, list_x + 13 + fill_w, y_row + 20, fill=col, outline="")

            if len(cats_to_show) == 1:
                pie_canvas.create_text(
                    list_x + 13,
                    y_row + 31,
                    text=f"Active SKUs: {c['skus']}   •   Low Stock Alert: ≤ {state['threshold']} units",
                    font=("Segoe UI", 7, "bold"),
                    anchor="w",
                    fill="#475569",
                )
                pie_canvas.create_rectangle(list_x + 13, y_row + 44, list_x + 110, y_row + 62, fill="#eff6ff", outline="#bfdbfe")
                pie_canvas.create_text(list_x + 61, y_row + 53, text=f"{c['skus']} Products", font=("Segoe UI", 7, "bold"), fill="#1d4ed8")

                pie_canvas.create_rectangle(list_x + 118, y_row + 44, right_x, y_row + 62, fill="#ecfdf5", outline="#a7f3d0")
                pie_canvas.create_text(
                    (list_x + 118 + right_x) / 2,
                    y_row + 53,
                    text=f"Healthy: {max(0, c['skus'] - state['low_stock_count'])}",
                    font=("Segoe UI", 7, "bold"),
                    fill="#047857",
                )

            y_row += min(34, row_h)

    pie_canvas.bind("<Configure>", _redraw_stock_dist)

    # 4. Recent Module Transactions Table
    table_card = tk.Frame(
        canvas, bg="#ffffff", bd=0, relief="flat", highlightthickness=1, highlightbackground="#cbd5e1"
    )

    t_header = tk.Frame(table_card, bg="#ffffff")
    t_header.pack(fill="x", padx=20, pady=10)
    tk.Label(
        t_header, text="📋  Recent Module Transactions", font=("Segoe UI", 11, "bold"), bg="#ffffff", fg="#0f172a"
    ).pack(side="left")

    columns = ("id", "type", "party", "date", "amount", "status")
    tree = ttk.Treeview(table_card, columns=columns, show="headings", height=6, style="Dash.Treeview")

    col_widths = [120, 100, 230, 125, 140, 110]
    for i, col in enumerate(columns):
        tree.heading(col, text=col.replace("_", " ").title())
        tree.column(col, width=col_widths[i], anchor="center")

    if state["transactions"]:
        for r in state["transactions"]:
            tree.insert("", "end", values=r)
    else:
        tree.insert("", "end", values=("—", "Info", "No sales or purchase records yet", "—", f"{curr} 0.00", "Ready"))

    tree.pack(fill="x", padx=20, pady=(0, 14))

    win_header = canvas.create_window((24, 18), window=header_box, anchor="nw")
    win_cards = canvas.create_window((24, 100), window=cards_frame, anchor="nw")
    win_analytics = canvas.create_window((24, 210), window=analytics_frame, anchor="nw")
    win_table = canvas.create_window((24, 460), window=table_card, anchor="nw")

    bg_holder = {"photo": None, "item": None, "size": (0, 0)}

    def _update_canvas_bg(w, h):
        if not resolved_bg or not HAS_PIL or not canvas.winfo_exists():
            return
        w = max(1, int(w))
        h = max(1, int(h))
        if bg_holder["size"] == (w, h) and bg_holder["item"] is not None:
            canvas.tag_lower(bg_holder["item"])
            return
        photo = _build_canvas_bg_photo(resolved_bg, w, h)
        if photo is not None:
            bg_holder["photo"] = photo
            bg_holder["size"] = (w, h)
            if bg_holder["item"] is None:
                bg_holder["item"] = canvas.create_image(0, 0, image=photo, anchor="nw")
            else:
                canvas.itemconfig(bg_holder["item"], image=photo)
            canvas.tag_lower(bg_holder["item"])

    def _layout_sections(event=None):
        if not canvas.winfo_exists():
            return
        cw = container.winfo_width()
        if cw <= 1:
            cw = canvas.winfo_width()
        if cw <= 1:
            cw = viewport.winfo_width()
        if cw <= 1:
            cw = 1100

        ch = max(400, container.winfo_height(), canvas.winfo_height())
        pad = 24
        inner_w = max(480, cw - pad * 2)

        canvas.itemconfig(win_header, width=inner_w)
        header_box.update_idletasks()
        h_hdr = max(68, header_box.winfo_reqheight())

        y_cards = 18 + h_hdr + 14
        canvas.coords(win_cards, pad, y_cards)
        canvas.itemconfig(win_cards, width=inner_w)
        cards_frame.update_idletasks()
        h_cards = max(86, cards_frame.winfo_reqheight())

        y_analytics = y_cards + h_cards + 16
        canvas.coords(win_analytics, pad, y_analytics)
        canvas.itemconfig(win_analytics, width=inner_w)
        analytics_frame.update_idletasks()
        h_analytics = max(245, analytics_frame.winfo_reqheight())

        y_table = y_analytics + h_analytics + 16
        canvas.coords(win_table, pad, y_table)
        canvas.itemconfig(win_table, width=inner_w)
        table_card.update_idletasks()
        h_table = max(205, table_card.winfo_reqheight())

        total_h = max(ch, y_table + h_table + 30)
        canvas.configure(scrollregion=(0, 0, cw, total_h))
        _update_canvas_bg(cw, total_h)

    container.bind("<Configure>", _layout_sections)
    canvas.bind("<Configure>", _layout_sections)
    canvas.after(50, _layout_sections)
    canvas.after(200, _layout_sections)

    def _on_mousewheel(event):
        try:
            if canvas.winfo_exists():
                canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        except tk.TclError:
            pass

    canvas.bind("<Enter>", lambda e: canvas.bind_all("<MouseWheel>", _on_mousewheel))
    canvas.bind("<Leave>", lambda e: canvas.unbind_all("<MouseWheel>"))

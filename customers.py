# customers.py
import os
import re
import sqlite3
import tkinter as tk
from tkinter import ttk, messagebox

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "pharmaflow.db")


def ensure_customers_table():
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
                city TEXT,
                state TEXT,
                status TEXT DEFAULT 'Active',
                notes TEXT,
                total_purchases REAL DEFAULT 0.0
            )
        """)
        cur.execute("PRAGMA table_info(customers)")
        cols = {r["name"] for r in cur.fetchall()}
        for col_sql in [
            "city TEXT",
            "state TEXT",
            "notes TEXT",
        ]:
            col_name = col_sql.split()[0]
            if col_name not in cols:
                cur.execute(f"ALTER TABLE customers ADD COLUMN {col_sql}")

        cur.execute("SELECT COUNT(*) FROM customers")
        if int(cur.fetchone()[0] or 0) == 0:
            seed = [
                ("CUST001", "Aarav Sharma", "9876543210", "aarav@gmail.com", "Malviya Nagar", "Jaipur", "Rajasthan", "Active", "", 48250.0),
                ("CUST002", "Neha Gupta", "9823456781", "neha@gmail.com", "Civil Lines", "Tonk", "Rajasthan", "Active", "", 32760.0),
                ("CUST003", "Rohit Verma", "9765432109", "rohit@gmail.com", "Vaishali Nagar", "Ajmer", "Rajasthan", "Active", "", 21480.0),
                ("CUST004", "Pooja Mehta", "9898989898", "pooja@gmail.com", "Mall Road", "Manali", "Himachal", "Active", "", 67900.0),
                ("CUST005", "Sahil Khan", "9777777777", "sahil@gmail.com", "Connaught Place", "New Delhi", "Delhi", "Active", "", 45120.0),
                ("CUST006", "Simran Bansal", "9123456780", "simran@gmail.com", "Ratanada", "Jodhpur", "Rajasthan", "Active", "", 28350.0),
                ("CUST007", "Kartik Rajput", "9012345678", "kartik@gmail.com", "Rani Bazar", "Bikaner", "Rajasthan", "Inactive", "", 12600.0),
                ("CUST008", "Anjali Singh", "9988776655", "anjali@gmail.com", "C-Scheme", "Jaipur", "Rajasthan", "Active", "", 38200.0),
                ("CUST009", "Devansh Yadav", "9345678901", "devansh@gmail.com", "Fatehpura", "Udaipur", "Rajasthan", "Active", "", 15720.0),
                ("CUST010", "Isha Patel", "9456789012", "isha@gmail.com", "Talwandi", "Kota", "Rajasthan", "Active", "", 52480.0),
            ]
            cur.executemany(
                """INSERT INTO customers
                   (customer_id, name, phone, email, address, city, state, status, notes, total_purchases)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                seed,
            )
        conn.commit()
    finally:
        conn.close()


def _next_customer_id(cur):
    cur.execute("SELECT customer_id FROM customers")
    max_num = 10
    for (cid,) in cur.fetchall():
        m = re.search(r"(\d+)$", str(cid or ""))
        if m:
            max_num = max(max_num, int(m.group(1)))
    return f"CUST{max_num + 1:03d}"


def fetch_all_customers():
    ensure_customers_table()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        cur = conn.cursor()
        cur.execute("""
            SELECT customer_id, name, phone, email, address, city, state, status, notes, total_purchases
            FROM customers
            ORDER BY customer_id ASC
        """)
        rows = []
        for r in cur.fetchall():
            city = (r["city"] or "").strip()
            state = (r["state"] or "").strip()
            addr = (r["address"] or "").strip()
            if city and state:
                loc = f"{city}, {state}"
            elif city or state:
                loc = city or state
            else:
                loc = addr or "—"
            rows.append({
                "customer_id": r["customer_id"],
                "name": r["name"],
                "phone": r["phone"] or "—",
                "email": r["email"] or "—",
                "address": addr,
                "city": city,
                "state": state,
                "location": loc,
                "status": r["status"] or "Active",
                "notes": r["notes"] or "",
                "total_purchases": float(r["total_purchases"] or 0.0),
            })
        return rows
    finally:
        conn.close()


class CustomersPage(tk.Frame):
    """PharmaFlow IMS Customer Management view matching the reference screen."""

    PAGE_SIZE = 10

    def __init__(self, parent, on_navigate=None, on_logout=None, embedded=False):
        super().__init__(parent, bg="#f4f7fb")
        self.on_navigate = on_navigate
        self.on_logout = on_logout
        self.embedded = embedded

        self.all_customers = fetch_all_customers()
        self.filtered_customers = list(self.all_customers)
        self.page_num = 1
        self.editing_id = None

        self.v_search = tk.StringVar()
        self.v_group = tk.StringVar(value="All Customers")
        self.v_status = tk.StringVar(value="All Status")

        self.v_name = tk.StringVar()
        self.v_phone = tk.StringVar()
        self.v_email = tk.StringVar()
        self.v_addr = tk.StringVar()
        self.v_city = tk.StringVar()
        self.v_state = tk.StringVar()
        self.v_cust_id = tk.StringVar(value="Auto generated")
        self.v_form_status = tk.StringVar(value="Active")

        self._kpi_labels = {}
        self._rows_container = None
        self._info_label = None
        self._pag_container = None
        self._notes_txt = None
        self._form_canvas = None

        self._build_ui()
        self._prepare_auto_id()
        self.refresh_view()

    def _build_ui(self):
        pad_x = 18 if self.embedded else 24
        pad_y = 14 if self.embedded else 16
        main = tk.Frame(self, bg="#f4f7fb")
        main.pack(fill="both", expand=True, padx=pad_x, pady=pad_y)

        # Header Banner
        banner = tk.Frame(main, bg="#f4f7fb")
        banner.pack(fill="x", pady=(0, 12))

        left = tk.Frame(banner, bg="#f4f7fb")
        left.pack(side="left")

        icon_box = tk.Frame(left, bg="#e0ecff", width=44, height=44, highlightthickness=1, highlightbackground="#bfdbfe")
        icon_box.pack(side="left", padx=(0, 12))
        icon_box.pack_propagate(False)
        tk.Label(icon_box, text="👥", font=("Segoe UI", 17), bg="#e0ecff", fg="#1d6fe8").place(relx=0.5, rely=0.5, anchor="center")

        title_col = tk.Frame(left, bg="#f4f7fb")
        title_col.pack(side="left")
        tk.Label(title_col, text="Customer Management", font=("Segoe UI", 17, "bold"), bg="#f4f7fb", fg="#0f172a").pack(anchor="w")
        tk.Label(title_col, text="Manage your customer details and purchase history", font=("Segoe UI", 9), bg="#f4f7fb", fg="#64748b").pack(anchor="w")

        tk.Button(
            banner,
            text="+  Add New Customer",
            font=("Segoe UI", 9, "bold"),
            bg="#1d6fe8",
            fg="#ffffff",
            activebackground="#155ec7",
            activeforeground="#ffffff",
            bd=0,
            padx=16,
            pady=8,
            cursor="hand2",
            command=self._focus_new_customer,
        ).pack(side="right")

        # 4 KPI Cards
        kpi_row = tk.Frame(main, bg="#f4f7fb")
        kpi_row.pack(fill="x", pady=(0, 12))
        for i in range(4):
            kpi_row.columnconfigure(i, weight=1, uniform="ckpi")

        kpi_specs = [
            ("total", "Total Customers", "126", "↑ +8 this month", "#15803d", "👥", "#dbeafe", "#1d6fe8", "#eff6ff", "#bfdbfe"),
            ("active", "Active Customers", "112", "↑ +6 this month", "#15803d", "👤+", "#dcfce7", "#16a34a", "#f0fdf4", "#bbf7d0"),
            ("inactive", "Inactive Customers", "14", "↓ +2 this month", "#dc2626", "👤-", "#ede9fe", "#7c3aed", "#f5f3ff", "#ddd6fe"),
            ("purchases", "Total Purchases (₹)", "₹ 6,34,800", "↑ +12% vs last month", "#15803d", "🛒", "#fee2e2", "#e11d48", "#fff1f2", "#fecdd3"),
        ]

        for idx, (key, title, val, delta, dcol, icon, ibg, ifg, cbg, bc) in enumerate(kpi_specs):
            card = tk.Frame(kpi_row, bg=cbg, highlightthickness=1, highlightbackground=bc, padx=14, pady=10)
            card.grid(row=0, column=idx, sticky="nsew", padx=(0 if idx == 0 else 6, 0 if idx == 3 else 6))

            top = tk.Frame(card, bg=cbg)
            top.pack(fill="x")

            ib = tk.Frame(top, bg=ibg, width=38, height=38)
            ib.pack(side="left", padx=(0, 10))
            ib.pack_propagate(False)
            tk.Label(ib, text=icon, font=("Segoe UI", 12, "bold"), bg=ibg, fg=ifg).place(relx=0.5, rely=0.5, anchor="center")

            mid = tk.Frame(top, bg=cbg)
            mid.pack(side="left", fill="x", expand=True)
            tk.Label(mid, text=title, font=("Segoe UI", 8, "bold"), bg=cbg, fg="#334155").pack(anchor="w")
            lbl_v = tk.Label(mid, text=val, font=("Segoe UI", 15, "bold"), bg=cbg, fg="#0f172a")
            lbl_v.pack(anchor="w")
            tk.Label(mid, text=delta, font=("Segoe UI", 8, "bold"), bg=cbg, fg=dcol).pack(anchor="w")
            self._kpi_labels[key] = lbl_v

        # Filter Bar
        flt_bar = tk.Frame(main, bg="#ffffff", highlightthickness=1, highlightbackground="#e2e8f0", padx=12, pady=8)
        flt_bar.pack(fill="x", pady=(0, 12))

        s_box = tk.Frame(flt_bar, bg="#f8fafc", highlightthickness=1, highlightbackground="#cbd5e1")
        s_box.pack(side="left", fill="x", expand=True, padx=(0, 8))
        tk.Label(s_box, text="🔍", font=("Segoe UI", 9), bg="#f8fafc", fg="#64748b", padx=8).pack(side="left")
        ent_s = tk.Entry(s_box, textvariable=self.v_search, font=("Segoe UI", 9), bg="#f8fafc", fg="#1e293b", bd=0)
        ent_s.pack(side="left", fill="x", expand=True, pady=5)
        ent_s.insert(0, "Search by name, phone, email or customer ID...")
        ent_s.bind("<FocusIn>", lambda e: ent_s.get().startswith("Search by name") and ent_s.delete(0, "end"))
        ent_s.bind("<KeyRelease>", lambda e: self._apply_filters())

        cb_grp = ttk.Combobox(
            flt_bar,
            textvariable=self.v_group,
            values=["All Customers", "High Value (> ₹40k)", "Repeat Buyers"],
            state="readonly",
            width=18,
            font=("Segoe UI", 9),
        )
        cb_grp.pack(side="left", padx=(0, 8), ipady=2)
        cb_grp.bind("<<ComboboxSelected>>", lambda e: self._apply_filters())

        cb_st = ttk.Combobox(
            flt_bar,
            textvariable=self.v_status,
            values=["All Status", "Active", "Inactive"],
            state="readonly",
            width=14,
            font=("Segoe UI", 9),
        )
        cb_st.pack(side="left", padx=(0, 8), ipady=2)
        cb_st.bind("<<ComboboxSelected>>", lambda e: self._apply_filters())

        tk.Button(
            flt_bar,
            text="▽  Filter",
            font=("Segoe UI", 9, "bold"),
            bg="#f8fafc",
            fg="#1e293b",
            highlightthickness=1,
            highlightbackground="#cbd5e1",
            bd=0,
            padx=12,
            pady=5,
            cursor="hand2",
            command=self._apply_filters,
        ).pack(side="left")

        # Main Split: Left Customer List + Right Scrollable Add New Customer Form
        split = tk.Frame(main, bg="#f4f7fb")
        split.pack(fill="both", expand=True)
        split.columnconfigure(0, weight=7, uniform="custcol")
        split.columnconfigure(1, weight=3, uniform="custcol")
        split.rowconfigure(0, weight=1)

        # Left Card: Customer List
        list_card = tk.Frame(split, bg="#ffffff", highlightthickness=1, highlightbackground="#e2e8f0", padx=14, pady=12)
        list_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        tk.Label(list_card, text="⊞  Customer List", font=("Segoe UI", 11, "bold"), bg="#ffffff", fg="#0f172a").pack(anchor="w", pady=(0, 8))

        th = tk.Frame(list_card, bg="#f8fafc", pady=6)
        th.pack(fill="x")
        headers = [
            ("S.No.", 6),
            ("Customer ID", 10),
            ("Name", 15),
            ("Phone", 12),
            ("Email", 17),
            ("Address", 16),
            ("Status", 9),
            ("Total Purchases (₹)", 14),
            ("Actions", 10),
        ]
        for title, w in headers:
            tk.Label(th, text=title, font=("Segoe UI", 8, "bold"), bg="#f8fafc", fg="#475569", width=w, anchor="w").pack(side="left", padx=2)

        self._rows_container = tk.Frame(list_card, bg="#ffffff")
        self._rows_container.pack(fill="both", expand=True)

        foot = tk.Frame(list_card, bg="#ffffff")
        foot.pack(fill="x", pady=(8, 0))
        self._info_label = tk.Label(foot, text="Showing 1–10 of 10 customers", font=("Segoe UI", 8), bg="#ffffff", fg="#64748b")
        self._info_label.pack(side="left")
        self._pag_container = tk.Frame(foot, bg="#ffffff")
        self._pag_container.pack(side="right")

        # Right Card: Add New Customer (with Scrollable Body)
        form_card = tk.Frame(split, bg="#ffffff", highlightthickness=1, highlightbackground="#e2e8f0", padx=12, pady=10)
        form_card.grid(row=0, column=1, sticky="nsew", padx=(8, 0))

        fh = tk.Frame(form_card, bg="#ffffff")
        fh.pack(fill="x", pady=(0, 6))
        tk.Label(fh, text="⊞  Add New Customer", font=("Segoe UI", 11, "bold"), bg="#ffffff", fg="#0f172a").pack(side="left")
        tk.Button(fh, text="✕", font=("Segoe UI", 9, "bold"), bg="#ffffff", fg="#64748b", bd=0, cursor="hand2", command=self._reset_form).pack(side="right")

        scroll_wrap = tk.Frame(form_card, bg="#ffffff")
        scroll_wrap.pack(fill="both", expand=True)

        self._form_canvas = tk.Canvas(scroll_wrap, bg="#ffffff", highlightthickness=0, bd=0)
        f_scroll = ttk.Scrollbar(scroll_wrap, orient="vertical", command=self._form_canvas.yview)
        self._form_canvas.configure(yscrollcommand=f_scroll.set)

        f_scroll.pack(side="right", fill="y")
        self._form_canvas.pack(side="left", fill="both", expand=True)

        form_body = tk.Frame(self._form_canvas, bg="#ffffff", padx=2, pady=2)
        form_win = self._form_canvas.create_window((0, 0), window=form_body, anchor="nw")

        def _sync_form_scroll(e=None):
            if self._form_canvas and self._form_canvas.winfo_exists():
                self._form_canvas.configure(scrollregion=self._form_canvas.bbox("all"))

        def _sync_form_width(e):
            if self._form_canvas and self._form_canvas.winfo_exists():
                self._form_canvas.itemconfig(form_win, width=e.width)

        form_body.bind("<Configure>", _sync_form_scroll)
        self._form_canvas.bind("<Configure>", _sync_form_width)

        def _on_form_wheel(event):
            try:
                if self._form_canvas and self._form_canvas.winfo_exists():
                    self._form_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
            except tk.TclError:
                pass

        self._form_canvas.bind("<Enter>", lambda e: self._form_canvas.bind_all("<MouseWheel>", _on_form_wheel))
        self._form_canvas.bind("<Leave>", lambda e: self._form_canvas.unbind_all("<MouseWheel>"))

        tk.Label(form_body, text="Basic Information", font=("Segoe UI", 9, "bold"), bg="#ffffff", fg="#0f172a").pack(anchor="w", pady=(0, 3))

        self._labeled_entry(form_body, "Customer Name *", self.v_name)
        self._labeled_entry(form_body, "Phone Number *", self.v_phone)
        self._labeled_entry(form_body, "Email Address", self.v_email)

        tk.Label(form_body, text="Address", font=("Segoe UI", 9, "bold"), bg="#ffffff", fg="#0f172a").pack(anchor="w", pady=(4, 2))
        self._labeled_entry(form_body, "Full Address", self.v_addr)

        cs_row = tk.Frame(form_body, bg="#ffffff")
        cs_row.pack(fill="x", pady=(0, 5))
        cs_row.columnconfigure(0, weight=1)
        cs_row.columnconfigure(1, weight=1)

        c_col = tk.Frame(cs_row, bg="#ffffff")
        c_col.grid(row=0, column=0, sticky="ew", padx=(0, 4))
        tk.Label(c_col, text="City", font=("Segoe UI", 8, "bold"), bg="#ffffff", fg="#334155").pack(anchor="w")
        ttk.Entry(c_col, textvariable=self.v_city, font=("Segoe UI", 8)).pack(fill="x", ipady=2)

        s_col = tk.Frame(cs_row, bg="#ffffff")
        s_col.grid(row=0, column=1, sticky="ew", padx=(4, 0))
        tk.Label(s_col, text="State", font=("Segoe UI", 8, "bold"), bg="#ffffff", fg="#334155").pack(anchor="w")
        ttk.Entry(s_col, textvariable=self.v_state, font=("Segoe UI", 8)).pack(fill="x", ipady=2)

        tk.Label(form_body, text="Other Details", font=("Segoe UI", 9, "bold"), bg="#ffffff", fg="#0f172a").pack(anchor="w", pady=(4, 2))

        tk.Label(form_body, text="Customer ID", font=("Segoe UI", 8, "bold"), bg="#ffffff", fg="#334155").pack(anchor="w")
        tk.Entry(form_body, textvariable=self.v_cust_id, state="readonly", font=("Segoe UI", 8), bg="#f1f5f9", fg="#64748b", relief="flat").pack(fill="x", ipady=2, pady=(0, 4))

        tk.Label(form_body, text="Status", font=("Segoe UI", 8, "bold"), bg="#ffffff", fg="#334155").pack(anchor="w")
        ttk.Combobox(form_body, textvariable=self.v_form_status, values=["Active", "Inactive"], state="readonly", font=("Segoe UI", 8)).pack(fill="x", ipady=2, pady=(0, 4))

        tk.Label(form_body, text="Notes", font=("Segoe UI", 8, "bold"), bg="#ffffff", fg="#334155").pack(anchor="w")
        self._notes_txt = tk.Text(form_body, height=2, font=("Segoe UI", 8), bg="#ffffff", fg="#1e293b", highlightthickness=1, highlightbackground="#cbd5e1", bd=0)
        self._notes_txt.pack(fill="x", pady=(0, 8))

        btn_row = tk.Frame(form_body, bg="#ffffff")
        btn_row.pack(fill="x", pady=(2, 4))

        tk.Button(
            btn_row,
            text="Reset",
            font=("Segoe UI", 8, "bold"),
            bg="#ffffff",
            fg="#334155",
            highlightthickness=1,
            highlightbackground="#cbd5e1",
            bd=0,
            padx=12,
            pady=6,
            cursor="hand2",
            command=self._reset_form,
        ).pack(side="left", fill="x", expand=True, padx=(0, 4))

        tk.Button(
            btn_row,
            text="💾  Save Customer",
            font=("Segoe UI", 8, "bold"),
            bg="#1d6fe8",
            fg="#ffffff",
            bd=0,
            padx=12,
            pady=6,
            cursor="hand2",
            command=self._save_customer,
        ).pack(side="right", fill="x", expand=True, padx=(4, 0))

    def _labeled_entry(self, parent, label, var):
        tk.Label(parent, text=label, font=("Segoe UI", 8, "bold"), bg="#ffffff", fg="#334155").pack(anchor="w")
        ent = ttk.Entry(parent, textvariable=var, font=("Segoe UI", 8))
        ent.pack(fill="x", ipady=2, pady=(0, 4))
        return ent

    def _prepare_auto_id(self):
        ensure_customers_table()
        conn = sqlite3.connect(DB_PATH)
        try:
            cur = conn.cursor()
            self.v_cust_id.set(_next_customer_id(cur))
        finally:
            conn.close()

    def _focus_new_customer(self):
        self.editing_id = None
        self._reset_form()

    def _reset_form(self):
        self.editing_id = None
        self.v_name.set("")
        self.v_phone.set("")
        self.v_email.set("")
        self.v_addr.set("")
        self.v_city.set("")
        self.v_state.set("")
        self.v_form_status.set("Active")
        if self._notes_txt:
            self._notes_txt.delete("1.0", "end")
        self._prepare_auto_id()
        if self._form_canvas and self._form_canvas.winfo_exists():
            self._form_canvas.yview_moveto(0.0)

    def _save_customer(self):
        name = self.v_name.get().strip()
        phone = self.v_phone.get().strip()
        if not name or not phone:
            messagebox.showwarning("Required Fields", "Please enter both Customer Name and Phone Number.", parent=self)
            return

        email = self.v_email.get().strip()
        addr = self.v_addr.get().strip()
        city = self.v_city.get().strip()
        state = self.v_state.get().strip()
        status = self.v_form_status.get() or "Active"
        notes = self._notes_txt.get("1.0", "end").strip() if self._notes_txt else ""

        ensure_customers_table()
        conn = sqlite3.connect(DB_PATH)
        try:
            cur = conn.cursor()
            if self.editing_id:
                cur.execute(
                    """UPDATE customers
                       SET name=?, phone=?, email=?, address=?, city=?, state=?, status=?, notes=?
                       WHERE customer_id=?""",
                    (name, phone, email, addr, city, state, status, notes, self.editing_id),
                )
            else:
                cid = _next_customer_id(cur)
                cur.execute(
                    """INSERT INTO customers
                       (customer_id, name, phone, email, address, city, state, status, notes, total_purchases)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0.0)""",
                    (cid, name, phone, email, addr, city, state, status, notes),
                )
            conn.commit()
        finally:
            conn.close()

        self.all_customers = fetch_all_customers()
        self._apply_filters()
        self._reset_form()
        messagebox.showinfo("Saved", "Customer record saved to database.", parent=self)

    def _edit_customer(self, cust):
        self.editing_id = cust["customer_id"]
        self.v_cust_id.set(cust["customer_id"])
        self.v_name.set(cust["name"])
        self.v_phone.set("" if cust["phone"] == "—" else cust["phone"])
        self.v_email.set("" if cust["email"] == "—" else cust["email"])
        self.v_addr.set(cust["address"])
        self.v_city.set(cust["city"])
        self.v_state.set(cust["state"])
        self.v_form_status.set(cust["status"])
        if self._notes_txt:
            self._notes_txt.delete("1.0", "end")
            self._notes_txt.insert("1.0", cust["notes"])

    def _view_customer(self, cust):
        messagebox.showinfo(
            f"Customer Details — {cust['customer_id']}",
            f"Name: {cust['name']}\n"
            f"Phone: {cust['phone']}\n"
            f"Email: {cust['email']}\n"
            f"Location: {cust['location']}\n"
            f"Status: {cust['status']}\n"
            f"Total Purchases: ₹ {cust['total_purchases']:,.2f}",
            parent=self,
        )

    def _delete_customer(self, cust):
        if not messagebox.askyesno("Delete Customer", f"Delete {cust['name']} ({cust['customer_id']})?", parent=self):
            return
        ensure_customers_table()
        conn = sqlite3.connect(DB_PATH)
        try:
            conn.execute("DELETE FROM customers WHERE customer_id = ?", (cust["customer_id"],))
            conn.commit()
        finally:
            conn.close()
        self.all_customers = fetch_all_customers()
        self._apply_filters()

    def _apply_filters(self):
        raw_q = self.v_search.get().strip().lower()
        q = "" if raw_q.startswith("search by name") else raw_q
        grp = self.v_group.get()
        st = self.v_status.get()

        res = []
        for c in self.all_customers:
            if q and q not in c["name"].lower() and q not in c["phone"].lower() and q not in c["email"].lower() and q not in c["customer_id"].lower():
                continue
            if st != "All Status" and c["status"] != st:
                continue
            if grp == "High Value (> ₹40k)" and c["total_purchases"] <= 40000:
                continue
            if grp == "Repeat Buyers" and c["total_purchases"] < 25000:
                continue
            res.append(c)

        self.filtered_customers = res
        self.page_num = 1
        self.refresh_view()

    def refresh_view(self):
        tot = len(self.all_customers)
        act = sum(1 for c in self.all_customers if c["status"] == "Active")
        inact = sum(1 for c in self.all_customers if c["status"] != "Active")
        pur_sum = sum(float(c["total_purchases"] or 0.0) for c in self.all_customers)

        self._kpi_labels["total"].config(text=f"{tot:,}")
        self._kpi_labels["active"].config(text=f"{act:,}")
        self._kpi_labels["inactive"].config(text=f"{inact:,}")
        self._kpi_labels["purchases"].config(text=f"₹ {pur_sum:,.0f}")

        self._render_table()

    def _render_table(self):
        for w in self._rows_container.winfo_children():
            w.destroy()

        total_rows = len(self.filtered_customers)
        total_pages = max(1, (total_rows + self.PAGE_SIZE - 1) // self.PAGE_SIZE)
        self.page_num = max(1, min(self.page_num, total_pages))

        start_idx = (self.page_num - 1) * self.PAGE_SIZE
        end_idx = min(total_rows, start_idx + self.PAGE_SIZE)
        page_rows = self.filtered_customers[start_idx:end_idx]

        for idx, c in enumerate(page_rows, start=start_idx + 1):
            r = tk.Frame(self._rows_container, bg="#ffffff", pady=5)
            r.pack(fill="x")
            tk.Frame(self._rows_container, bg="#f1f5f9", height=1).pack(fill="x")

            tk.Label(r, text=f"{idx}.", font=("Segoe UI", 8), bg="#ffffff", fg="#475569", width=6, anchor="w").pack(side="left", padx=2)
            tk.Label(r, text=c["customer_id"], font=("Segoe UI", 8, "bold"), bg="#ffffff", fg="#1e293b", width=10, anchor="w").pack(side="left", padx=2)
            tk.Label(r, text=c["name"], font=("Segoe UI", 8), bg="#ffffff", fg="#0f172a", width=15, anchor="w").pack(side="left", padx=2)
            tk.Label(r, text=c["phone"], font=("Segoe UI", 8), bg="#ffffff", fg="#334155", width=12, anchor="w").pack(side="left", padx=2)
            tk.Label(r, text=c["email"], font=("Segoe UI", 8), bg="#ffffff", fg="#334155", width=17, anchor="w").pack(side="left", padx=2)
            tk.Label(r, text=c["location"], font=("Segoe UI", 8), bg="#ffffff", fg="#334155", width=16, anchor="w").pack(side="left", padx=2)

            is_act = c["status"] == "Active"
            tk.Label(
                r,
                text=c["status"],
                font=("Segoe UI", 7, "bold"),
                bg="#dcfce7" if is_act else "#fee2e2",
                fg="#15803d" if is_act else "#dc2626",
                padx=8,
                pady=1,
            ).pack(side="left", padx=4)

            tk.Label(r, text=f"₹ {c['total_purchases']:,.0f}", font=("Segoe UI", 8, "bold"), bg="#ffffff", fg="#0f172a", width=13, anchor="w").pack(side="left", padx=2)

            act_f = tk.Frame(r, bg="#ffffff")
            act_f.pack(side="right", padx=2)
            tk.Button(act_f, text="✏", font=("Segoe UI", 8), bg="#eff6ff", fg="#1d6fe8", bd=0, padx=4, cursor="hand2", command=lambda item=c: self._edit_customer(item)).pack(side="left", padx=1)
            tk.Button(act_f, text="👁", font=("Segoe UI", 8), bg="#f0f9ff", fg="#0284c7", bd=0, padx=4, cursor="hand2", command=lambda item=c: self._view_customer(item)).pack(side="left", padx=1)
            tk.Button(act_f, text="🗑", font=("Segoe UI", 8), bg="#fef2f2", fg="#ef4444", bd=0, padx=4, cursor="hand2", command=lambda item=c: self._delete_customer(item)).pack(side="left", padx=1)

        if total_rows == 0:
            self._info_label.config(text="Showing 0 customers")
        else:
            self._info_label.config(text=f"Showing {start_idx + 1}–{end_idx} of {total_rows} customers")

        for w in self._pag_container.winfo_children():
            w.destroy()

        btn_tokens = ["<"] + [str(i) for i in range(1, total_pages + 1)] + [">"]
        for tok in btn_tokens:
            active = tok == str(self.page_num)
            tk.Button(
                self._pag_container,
                text=tok,
                font=("Segoe UI", 8, "bold"),
                bg="#1d6fe8" if active else "#f1f5f9",
                fg="#ffffff" if active else "#475569",
                bd=0,
                width=3,
                pady=2,
                cursor="hand2",
                command=lambda t=tok: self._go_page(t),
            ).pack(side="left", padx=2)

    def _go_page(self, tok):
        total_pages = max(1, (len(self.filtered_customers) + self.PAGE_SIZE - 1) // self.PAGE_SIZE)
        if tok.isdigit():
            self.page_num = int(tok)
        elif tok == "<" and self.page_num > 1:
            self.page_num -= 1
        elif tok == ">" and self.page_num < total_pages:
            self.page_num += 1
        self._render_table()


def render_customers_module(viewport, card_bg="#ffffff", text_muted="#64748b", theme=None, on_navigate=None, on_logout=None):
    for w in viewport.winfo_children():
        w.destroy()
    page = CustomersPage(viewport, on_navigate=on_navigate, on_logout=on_logout, embedded=True)
    page.pack(fill="both", expand=True)
    return page


if __name__ == "__main__":
    root = tk.Tk()
    root.title("PharmaFlow IMS - Customer Management")
    root.geometry("1420x840")
    root.minsize(1100, 700)
    app = CustomersPage(root, embedded=False)
    app.pack(fill="both", expand=True)
    root.mainloop()

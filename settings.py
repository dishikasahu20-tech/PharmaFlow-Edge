import hashlib
import os
import shutil
import sqlite3
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from datetime import datetime
from PIL import Image, ImageTk

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "pharmaflow.db")
BACKUP_DIR = os.path.join(BASE_DIR, "backups")
ASSETS_DIR = os.path.join(BASE_DIR, "assets")


def _hash_password(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def ensure_settings_tables():
    os.makedirs(BACKUP_DIR, exist_ok=True)
    os.makedirs(ASSETS_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        cur = conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                role TEXT DEFAULT 'Admin',
                email TEXT DEFAULT 'admin@pharmaflow.com',
                phone TEXT DEFAULT '+91 98765 43210'
            )
        """)
        cur.execute("PRAGMA table_info(users)")
        cols = {r["name"] for r in cur.fetchall()}
        if "email" not in cols:
            cur.execute("ALTER TABLE users ADD COLUMN email TEXT DEFAULT 'admin@pharmaflow.com'")
        if "phone" not in cols:
            cur.execute("ALTER TABLE users ADD COLUMN phone TEXT DEFAULT '+91 98765 43210'")

        cur.execute("SELECT COUNT(*) FROM users WHERE username = 'Admin'")
        if cur.fetchone()[0] == 0:
            cur.execute(
                "INSERT INTO users (username, password_hash, role, email, phone) VALUES (?, ?, 'Admin', ?, ?)",
                ("Admin", _hash_password("admin123"), "admin@pharmaflow.com", "+91 98765 43210"),
            )

        cur.execute("""
            CREATE TABLE IF NOT EXISTS app_settings (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                admin_name TEXT DEFAULT 'Admin',
                email TEXT DEFAULT 'admin@pharmaflow.com',
                phone TEXT DEFAULT '+91 98765 43210',
                admin_avatar_path TEXT DEFAULT '',
                low_stock_threshold INTEGER DEFAULT 5,
                expiry_alert_days INTEGER DEFAULT 30,
                default_stock_unit TEXT DEFAULT 'Boxes',
                low_stock_notifications INTEGER DEFAULT 1,
                pharmacy_name TEXT DEFAULT 'PharmaFlow Pharmacy',
                pharmacy_address TEXT DEFAULT '123 Medical Street, Jaipur',
                pharmacy_phone TEXT DEFAULT '+91 98765 43210',
                gst_number TEXT DEFAULT '07ABCDE1234F1Z5',
                pharmacy_logo_path TEXT DEFAULT '',
                last_backup_at TEXT DEFAULT '16 Oct 2026, 03:45 PM',
                invoice_prefix TEXT DEFAULT 'INV-',
                currency TEXT DEFAULT '₹ INR',
                default_gst_rate TEXT DEFAULT '18%',
                show_logo_on_invoice INTEGER DEFAULT 1,
                print_invoice_auto INTEGER DEFAULT 0,
                theme_mode TEXT DEFAULT 'Light',
                date_format TEXT DEFAULT 'DD-MM-YYYY',
                language TEXT DEFAULT 'English',
                enable_notifications INTEGER DEFAULT 1
            )
        """)
        cur.execute("PRAGMA table_info(app_settings)")
        s_cols = {r["name"] for r in cur.fetchall()}
        if "admin_avatar_path" not in s_cols:
            cur.execute("ALTER TABLE app_settings ADD COLUMN admin_avatar_path TEXT DEFAULT ''")

        cur.execute("SELECT COUNT(*) FROM app_settings WHERE id = 1")
        if cur.fetchone()[0] == 0:
            cur.execute("INSERT INTO app_settings (id) VALUES (1)")
        conn.commit()
    finally:
        conn.close()


def load_settings_data():
    ensure_settings_tables()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        cur = conn.cursor()
        cur.execute("SELECT * FROM app_settings WHERE id = 1")
        row = cur.fetchone()
        return dict(row) if row else {}
    finally:
        conn.close()


def save_settings_fields(updates: dict):
    ensure_settings_tables()
    if not updates:
        return
    conn = sqlite3.connect(DB_PATH)
    try:
        cur = conn.cursor()
        assignments = ", ".join(f"{k} = ?" for k in updates.keys())
        vals = list(updates.values())
        cur.execute(f"UPDATE app_settings SET {assignments} WHERE id = 1", vals)
        conn.commit()
    finally:
        conn.close()


class ToggleSwitch(tk.Canvas):
    """Pill-shaped toggle switch matching the screenshot."""

    def __init__(self, parent, variable: tk.BooleanVar, on_toggle=None, width=44, height=22, **kwargs):
        super().__init__(parent, width=width, height=height, highlightthickness=0, bd=0, cursor="hand2", **kwargs)
        self.var = variable
        self.on_toggle = on_toggle
        self.w = width
        self.h = height
        self.bind("<Button-1>", self._toggle)
        self.var.trace_add("write", lambda *_: self.redraw())
        self.redraw()

    def _toggle(self, event=None):
        self.var.set(not self.var.get())
        if callable(self.on_toggle):
            self.on_toggle(self.var.get())

    def redraw(self):
        self.delete("all")
        active = bool(self.var.get())
        track_col = "#1d6fe8" if active else "#cbd5e1"
        r = self.h // 2
        self.create_oval(0, 0, self.h, self.h, fill=track_col, outline=track_col)
        self.create_oval(self.w - self.h, 0, self.w, self.h, fill=track_col, outline=track_col)
        self.create_rectangle(r, 0, self.w - r, self.h, fill=track_col, outline=track_col)

        pad = 3
        knob_d = self.h - pad * 2
        kx = (self.w - pad - knob_d) if active else pad
        self.create_oval(kx, pad, kx + knob_d, pad + knob_d, fill="#ffffff", outline="#ffffff")


class SettingsPage(tk.Frame):
    """Settings page matching the screenshot; hides outer chrome when embedded in dashboard."""

    SECTIONS = [
        ("👤", "Profile Settings"),
        ("🔒", "Security Settings"),
        ("📦", "Inventory Settings"),
        ("🏪", "Pharmacy Information"),
        ("🗄️", "Database & Backup"),
        ("🧾", "Sales & Invoice Settings"),
        ("🎨", "Appearance & Preferences"),
    ]

    def __init__(self, parent, on_theme_change=None, on_logout=None, on_navigate=None, embedded=False):
        super().__init__(parent, bg="#f4f7fb")
        self.on_theme_change = on_theme_change
        self.on_logout = on_logout
        self.on_navigate = on_navigate
        self.embedded = embedded
        self.data = load_settings_data()

        self.v_admin_name = tk.StringVar(value=self.data.get("admin_name", "Admin"))
        self.v_email = tk.StringVar(value=self.data.get("email", "admin@pharmaflow.com"))
        self.v_phone = tk.StringVar(value=self.data.get("phone", "+91 98765 43210"))
        self.v_avatar_path = tk.StringVar(value=self.data.get("admin_avatar_path", ""))

        self.v_curr_pwd = tk.StringVar()
        self.v_new_pwd = tk.StringVar()
        self.v_conf_pwd = tk.StringVar()

        self.v_low_stock = tk.StringVar(value=str(self.data.get("low_stock_threshold", 5)))
        self.v_expiry_days = tk.StringVar(value=str(self.data.get("expiry_alert_days", 30)))
        self.v_stock_unit = tk.StringVar(value=self.data.get("default_stock_unit", "Boxes"))
        self.v_low_stock_notif = tk.BooleanVar(value=bool(self.data.get("low_stock_notifications", 1)))

        self.v_pharm_name = tk.StringVar(value=self.data.get("pharmacy_name", "PharmaFlow Pharmacy"))
        self.v_pharm_addr = tk.StringVar(value=self.data.get("pharmacy_address", "123 Medical Street, Jaipur"))
        self.v_pharm_phone = tk.StringVar(value=self.data.get("pharmacy_phone", "+91 98765 43210"))
        self.v_gst_num = tk.StringVar(value=self.data.get("gst_number", "07ABCDE1234F1Z5"))
        self.v_logo_path = tk.StringVar(value=self.data.get("pharmacy_logo_path", ""))
        self.v_last_backup = tk.StringVar(value=self.data.get("last_backup_at", "16 Oct 2026, 03:45 PM"))

        self.v_inv_prefix = tk.StringVar(value=self.data.get("invoice_prefix", "INV-"))
        self.v_currency = tk.StringVar(value=self.data.get("currency", "₹ INR"))
        self.v_gst_rate = tk.StringVar(value=self.data.get("default_gst_rate", "18%"))
        self.v_show_logo = tk.BooleanVar(value=bool(self.data.get("show_logo_on_invoice", 1)))
        self.v_auto_print = tk.BooleanVar(value=bool(self.data.get("print_invoice_auto", 0)))

        self.v_theme_mode = tk.StringVar(value=self.data.get("theme_mode", "Light"))
        self.v_date_fmt = tk.StringVar(value=self.data.get("date_format", "DD-MM-YYYY"))
        self.v_language = tk.StringVar(value=self.data.get("language", "English"))
        self.v_enable_notif = tk.BooleanVar(value=bool(self.data.get("enable_notifications", 1)))

        self.active_section = "Profile Settings"
        self._avatar_photo = None
        self._logo_photo = None
        self._section_refs = {}
        self._nav_btns = {}

        self._build_ui()
        self._wire_auto_saves()

    def _wire_auto_saves(self):
        for var, col in [
            (self.v_low_stock, "low_stock_threshold"),
            (self.v_expiry_days, "expiry_alert_days"),
            (self.v_stock_unit, "default_stock_unit"),
            (self.v_inv_prefix, "invoice_prefix"),
            (self.v_currency, "currency"),
            (self.v_gst_rate, "default_gst_rate"),
            (self.v_date_fmt, "date_format"),
            (self.v_language, "language"),
        ]:
            var.trace_add("write", lambda *_, v=var, c=col: self._on_var_changed(c, v.get()))

        for bvar, col in [
            (self.v_show_logo, "show_logo_on_invoice"),
            (self.v_auto_print, "print_invoice_auto"),
            (self.v_enable_notif, "enable_notifications"),
        ]:
            bvar.trace_add("write", lambda *_, bv=bvar, c=col: self._quick_save({c: int(bv.get())}))

    def _on_var_changed(self, col, raw_val):
        if col in ("low_stock_threshold", "expiry_alert_days"):
            try:
                num = max(1, int(str(raw_val).strip()))
                self._quick_save({col: num})
            except ValueError:
                return
        else:
            self._quick_save({col: str(raw_val).strip()})

    def _quick_save(self, updates: dict):
        try:
            save_settings_fields(updates)
            self._flash_saved()
        except Exception as e:
            print(f"Settings save error: {e}")

    def _flash_saved(self):
        if hasattr(self, "saved_badge") and self.saved_badge.winfo_exists():
            self.saved_badge.config(text="✓  All Changes Saved  ✓", bg="#dcfce7", fg="#15803d")

    def _notify_top_avatar(self, path: str):
        top = self.winfo_toplevel()
        if hasattr(top, "refresh_admin_avatar") and callable(top.refresh_admin_avatar):
            top.refresh_admin_avatar(path)

    def _build_ui(self):
        if not self.embedded:
            top_bar = tk.Frame(self, bg="#ffffff", height=54, highlightthickness=1, highlightbackground="#e2e8f0")
            top_bar.pack(fill="x", side="top")
            top_bar.pack_propagate(False)

            right_hdr = tk.Frame(top_bar, bg="#ffffff")
            right_hdr.pack(side="right", padx=22)

            tk.Label(
                right_hdr,
                text=f"📅  {datetime.now().strftime('%d %b %Y')}",
                font=("Segoe UI", 9, "bold"),
                bg="#ffffff",
                fg="#334155",
            ).pack(side="left", padx=12)
            tk.Label(right_hdr, text="|", font=("Segoe UI", 10), bg="#ffffff", fg="#cbd5e1").pack(side="left", padx=4)
            tk.Label(right_hdr, text="👤  Admin ▾", font=("Segoe UI", 9, "bold"), bg="#ffffff", fg="#1e293b").pack(
                side="left", padx=12
            )
            tk.Label(right_hdr, text="|", font=("Segoe UI", 10), bg="#ffffff", fg="#cbd5e1").pack(side="left", padx=4)

            logout_btn = tk.Button(
                right_hdr,
                text="↪  Logout",
                font=("Segoe UI", 9, "bold"),
                bg="#ffffff",
                fg="#1e293b",
                bd=0,
                activebackground="#f1f5f9",
                cursor="hand2",
                command=self._handle_logout,
            )
            logout_btn.pack(side="left", padx=8)

        body = tk.Frame(self, bg="#f4f7fb")
        body.pack(fill="both", expand=True)

        if not self.embedded:
            self._build_left_sidebar(body)

        pad_x = 18 if self.embedded else 22
        pad_y = 14 if self.embedded else 16
        right_area = tk.Frame(body, bg="#f4f7fb")
        right_area.pack(side="left", fill="both", expand=True, padx=pad_x, pady=pad_y)

        banner = tk.Frame(right_area, bg="#f4f7fb")
        banner.pack(fill="x", pady=(0, 12))

        left_b = tk.Frame(banner, bg="#f4f7fb")
        left_b.pack(side="left")

        gear_box = tk.Frame(left_b, bg="#e0ecff", width=42, height=42, highlightthickness=1, highlightbackground="#bfdbfe")
        gear_box.pack(side="left", padx=(0, 12))
        gear_box.pack_propagate(False)
        tk.Label(gear_box, text="⚙", font=("Segoe UI", 17), bg="#e0ecff", fg="#1d6fe8").place(
            relx=0.5, rely=0.5, anchor="center"
        )

        title_txt = tk.Frame(left_b, bg="#f4f7fb")
        title_txt.pack(side="left")
        tk.Label(title_txt, text="Settings", font=("Segoe UI", 17, "bold"), bg="#f4f7fb", fg="#0f172a").pack(anchor="w")
        tk.Label(
            title_txt, text="Manage application settings and preferences", font=("Segoe UI", 9), bg="#f4f7fb", fg="#64748b"
        ).pack(anchor="w")

        self.saved_badge = tk.Label(
            banner,
            text="✓  All Changes Saved  ✓",
            font=("Segoe UI", 9, "bold"),
            bg="#dcfce7",
            fg="#15803d",
            padx=14,
            pady=7,
            highlightthickness=1,
            highlightbackground="#86efac",
        )
        self.saved_badge.pack(side="right")

        sub_and_cards = tk.Frame(right_area, bg="#f4f7fb")
        sub_and_cards.pack(fill="both", expand=True)

        self._build_sub_nav(sub_and_cards)

        canvas_wrap = tk.Frame(sub_and_cards, bg="#f4f7fb")
        canvas_wrap.pack(side="left", fill="both", expand=True, padx=(14, 0))

        self.canvas = tk.Canvas(canvas_wrap, bg="#f4f7fb", highlightthickness=0, bd=0)
        v_scroll = ttk.Scrollbar(canvas_wrap, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=v_scroll.set)

        v_scroll.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)

        self.cards_container = tk.Frame(self.canvas, bg="#f4f7fb")
        self.canvas_win = self.canvas.create_window((0, 0), window=self.cards_container, anchor="nw")

        self.cards_container.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfig(self.canvas_win, width=e.width))
        self.canvas.bind("<Enter>", lambda e: self.canvas.bind_all("<MouseWheel>", self._on_mousewheel))
        self.canvas.bind("<Leave>", lambda e: self.canvas.unbind_all("<MouseWheel>"))

        self._build_cards_grid()

    def _on_mousewheel(self, event):
        try:
            if self.canvas.winfo_exists():
                self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        except tk.TclError:
            pass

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

        main_modules = [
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

        for icon, label in main_modules:
            is_active = label == "Settings"
            bg_c = "#0a84ff" if is_active else "#081c3a"
            fg_c = "#ffffff" if is_active else "#cbd5e1"
            btn = tk.Button(
                sidebar,
                text=f"  {icon}   {label}",
                font=("Segoe UI", 10, "bold" if is_active else "normal"),
                bg=bg_c,
                fg=fg_c,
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
        tk.Label(footer, text="     Healthier Tomorrow", font=("Segoe UI", 9, "bold"), bg="#081c3a", fg="#ffffff").pack(
            anchor="w"
        )
        tk.Frame(footer, bg="#14b8a6", height=3, width=48).pack(anchor="w", pady=(6, 0))

    def _build_sub_nav(self, parent):
        nav_w = 190 if self.embedded else 205
        nav_card = tk.Frame(
            parent,
            bg="#ffffff",
            width=nav_w,
            highlightthickness=1,
            highlightbackground="#e2e8f0",
        )
        nav_card.pack(side="left", fill="y")
        nav_card.pack_propagate(False)

        tk.Frame(nav_card, bg="#ffffff", height=10).pack()
        for icon, name in self.SECTIONS:
            selected = name == self.active_section
            item = tk.Button(
                nav_card,
                text=f"  {icon}   {name}",
                font=("Segoe UI", 9, "bold" if selected else "normal"),
                bg="#e0ecff" if selected else "#ffffff",
                fg="#1d6fe8" if selected else "#334155",
                activebackground="#eff6ff",
                activeforeground="#1d6fe8",
                anchor="w",
                bd=0,
                padx=12,
                pady=10,
                cursor="hand2",
                command=lambda sec=name: self._select_section(sec),
            )
            item.pack(fill="x", padx=6, pady=2)
            self._nav_btns[name] = item

    def _select_section(self, sec_name):
        self.active_section = sec_name
        for name, btn in self._nav_btns.items():
            sel = name == sec_name
            btn.config(
                bg="#e0ecff" if sel else "#ffffff",
                fg="#1d6fe8" if sel else "#334155",
                font=("Segoe UI", 9, "bold" if sel else "normal"),
            )
        card = self._section_refs.get(sec_name)
        if card and card.winfo_exists():
            self.canvas.update_idletasks()
            total_h = max(1, self.cards_container.winfo_reqheight())
            y_pos = max(0, card.winfo_y() - 8)
            self.canvas.yview_moveto(min(1.0, y_pos / total_h))

    def _build_cards_grid(self):
        grid = tk.Frame(self.cards_container, bg="#f4f7fb")
        grid.pack(fill="both", expand=True)
        grid.columnconfigure(0, weight=1, uniform="col")
        grid.columnconfigure(1, weight=1, uniform="col")

        c_profile = self._card_frame(
            grid, "👤", "Profile Settings", "Update your personal information", "#dbeafe", "#1d6fe8", "#eef5ff"
        )
        c_profile.grid(row=0, column=0, sticky="nsew", padx=(0, 8), pady=(0, 12))
        self._section_refs["Profile Settings"] = c_profile
        self._fill_profile_card(c_profile)

        c_security = self._card_frame(
            grid, "🔒", "Security Settings", "Keep your account secure", "#dcfce7", "#16a34a", "#eefbf3"
        )
        c_security.grid(row=0, column=1, sticky="nsew", padx=(8, 0), pady=(0, 12))
        self._section_refs["Security Settings"] = c_security
        self._fill_security_card(c_security)

        c_inventory = self._card_frame(
            grid, "📦", "Inventory Settings", "Manage stock alerts and controls", "#ede9fe", "#7c3aed", "#f4f1ff"
        )
        c_inventory.grid(row=1, column=0, sticky="nsew", padx=(0, 8), pady=(0, 12))
        self._section_refs["Inventory Settings"] = c_inventory
        self._fill_inventory_card(c_inventory)

        c_pharmacy = self._card_frame(
            grid, "🏪", "Pharmacy Information", "Enter your pharmacy details", "#ccfbf1", "#0d9488", "#eefaf8"
        )
        c_pharmacy.grid(row=1, column=1, sticky="nsew", padx=(8, 0), pady=(0, 12))
        self._section_refs["Pharmacy Information"] = c_pharmacy
        self._fill_pharmacy_card(c_pharmacy)

        bottom_row = tk.Frame(self.cards_container, bg="#f4f7fb")
        bottom_row.pack(fill="both", expand=True)
        for idx in range(3):
            bottom_row.columnconfigure(idx, weight=1, uniform="bcol")

        c_db = self._card_frame(
            bottom_row, "🗄️", "Database & Backup", "Manage your database safely", "#fef3c7", "#d97706", "#fff9eb"
        )
        c_db.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        self._section_refs["Database & Backup"] = c_db
        self._fill_db_card(c_db)

        c_sales = self._card_frame(
            bottom_row, "🧾", "Sales & Invoice Settings", "Customize invoice preferences", "#e0e7ff", "#4f46e5", "#f2f4ff"
        )
        c_sales.grid(row=0, column=1, sticky="nsew", padx=6)
        self._section_refs["Sales & Invoice Settings"] = c_sales
        self._fill_sales_card(c_sales)

        c_appear = self._card_frame(
            bottom_row, "🎨", "Appearance & Preferences", "Personalize your application", "#fce7f3", "#db2777", "#fdf2f8"
        )
        c_appear.grid(row=0, column=2, sticky="nsew", padx=(6, 0))
        self._section_refs["Appearance & Preferences"] = c_appear
        self._fill_appearance_card(c_appear)

    def _card_frame(self, parent, icon, title, subtitle, badge_bg, badge_fg, hdr_bg):
        outer = tk.Frame(parent, bg="#ffffff", highlightthickness=1, highlightbackground="#e2e8f0")
        hdr = tk.Frame(outer, bg=hdr_bg, padx=12, pady=9)
        hdr.pack(fill="x")

        ib = tk.Frame(hdr, bg=badge_bg, width=30, height=30)
        ib.pack(side="left", padx=(0, 9))
        ib.pack_propagate(False)
        tk.Label(ib, text=icon, font=("Segoe UI", 12), bg=badge_bg, fg=badge_fg).place(relx=0.5, rely=0.5, anchor="center")

        tb = tk.Frame(hdr, bg=hdr_bg)
        tb.pack(side="left")
        tk.Label(tb, text=title, font=("Segoe UI", 10, "bold"), bg=hdr_bg, fg="#0f172a").pack(anchor="w")
        tk.Label(tb, text=subtitle, font=("Segoe UI", 8), bg=hdr_bg, fg="#64748b").pack(anchor="w")

        body = tk.Frame(outer, bg="#ffffff", padx=14, pady=12)
        body.pack(fill="both", expand=True)
        outer.body = body
        return outer

    def _fill_profile_card(self, card):
        b = card.body
        row = tk.Frame(b, bg="#ffffff")
        row.pack(fill="x")

        av_wrap = tk.Frame(row, bg="#ffffff", width=76, height=88, cursor="hand2")
        av_wrap.pack(side="left", padx=(0, 12), anchor="n")
        av_wrap.pack_propagate(False)

        self.av_canvas = tk.Canvas(av_wrap, width=72, height=72, bg="#ffffff", highlightthickness=0, cursor="hand2")
        self.av_canvas.pack(anchor="n")
        self.av_canvas.bind("<Button-1>", lambda e: self._pick_admin_avatar())
        av_wrap.bind("<Button-1>", lambda e: self._pick_admin_avatar())

        tk.Label(
            av_wrap, text="Set Photo", font=("Segoe UI", 7, "bold"), bg="#ffffff", fg="#1d6fe8", cursor="hand2"
        ).pack(anchor="n", pady=(1, 0))
        self._refresh_avatar_preview()

        fields = tk.Frame(row, bg="#ffffff")
        fields.pack(side="left", fill="x", expand=True)

        for lbl, var in [("Admin Name", self.v_admin_name), ("Email Address", self.v_email), ("Phone Number", self.v_phone)]:
            r = tk.Frame(fields, bg="#ffffff")
            r.pack(fill="x", pady=3)
            tk.Label(r, text=lbl, font=("Segoe UI", 9), bg="#ffffff", fg="#334155", width=13, anchor="w").pack(side="left")
            e = ttk.Entry(r, textvariable=var, font=("Segoe UI", 9))
            e.pack(side="left", fill="x", expand=True, ipady=2)

        btn_row = tk.Frame(fields, bg="#ffffff")
        btn_row.pack(fill="x", pady=(8, 0))
        tk.Button(
            btn_row,
            text="💾  Update Profile",
            font=("Segoe UI", 9, "bold"),
            bg="#1d6fe8",
            fg="#ffffff",
            bd=0,
            padx=12,
            pady=6,
            cursor="hand2",
            command=self._save_profile,
        ).pack(side="right")

    def _refresh_avatar_preview(self):
        if not hasattr(self, "av_canvas") or not self.av_canvas.winfo_exists():
            return
        self.av_canvas.delete("all")
        path = self.v_avatar_path.get().strip()
        if path and os.path.exists(path):
            try:
                img = Image.open(path).convert("RGBA").resize((64, 64), Image.Resampling.LANCZOS)
                self._avatar_photo = ImageTk.PhotoImage(img)
                self.av_canvas.create_oval(3, 3, 69, 69, outline="#2563eb", width=2)
                self.av_canvas.create_image(36, 36, image=self._avatar_photo)
                self.av_canvas.create_oval(48, 48, 68, 68, fill="#2563eb", outline="#ffffff", width=2)
                self.av_canvas.create_text(58, 58, text="📷", font=("Segoe UI", 8))
                return
            except Exception as e:
                print(f"Avatar preview error: {e}")

        self._avatar_photo = None
        self.av_canvas.create_oval(4, 4, 68, 68, fill="#dbeafe", outline="#93c5fd", width=2)
        self.av_canvas.create_oval(23, 16, 49, 40, fill="#3b82f6", outline="")
        self.av_canvas.create_arc(15, 40, 57, 76, start=0, extent=180, fill="#3b82f6", outline="")
        self.av_canvas.create_oval(48, 48, 68, 68, fill="#2563eb", outline="#ffffff", width=2)
        self.av_canvas.create_text(58, 58, text="📷", font=("Segoe UI", 8))

    def _pick_admin_avatar(self):
        file_path = filedialog.askopenfilename(
            title="Select Admin Profile Image",
            filetypes=[("Image Files", "*.png *.jpg *.jpeg *.webp *.bmp"), ("All Files", "*.*")],
        )
        if not file_path:
            return
        os.makedirs(ASSETS_DIR, exist_ok=True)
        ext = os.path.splitext(file_path)[1].lower() or ".png"
        dest_path = os.path.join(ASSETS_DIR, f"admin_avatar{ext}")
        try:
            shutil.copy2(file_path, dest_path)
            saved_path = dest_path
        except Exception:
            saved_path = file_path

        self.v_avatar_path.set(saved_path)
        save_settings_fields({"admin_avatar_path": saved_path})
        self._refresh_avatar_preview()
        self._notify_top_avatar(saved_path)
        self._flash_saved()

    def _save_profile(self):
        name = self.v_admin_name.get().strip() or "Admin"
        email = self.v_email.get().strip()
        phone = self.v_phone.get().strip()
        avatar = self.v_avatar_path.get().strip()
        save_settings_fields(
            {
                "admin_name": name,
                "email": email,
                "phone": phone,
                "admin_avatar_path": avatar,
            }
        )
        self._notify_top_avatar(avatar)
        self._flash_saved()
        messagebox.showinfo("Profile Updated", "Admin profile settings have been saved.")

    def _fill_security_card(self, card):
        b = card.body
        pwd_fields = [
            ("Current Password", self.v_curr_pwd),
            ("New Password", self.v_new_pwd),
            ("Confirm Password", self.v_conf_pwd),
        ]
        for lbl, var in pwd_fields:
            r = tk.Frame(b, bg="#ffffff")
            r.pack(fill="x", pady=3)
            tk.Label(r, text=lbl, font=("Segoe UI", 9), bg="#ffffff", fg="#334155", width=15, anchor="w").pack(side="left")
            wrap = tk.Frame(r, bg="#ffffff", highlightthickness=1, highlightbackground="#cbd5e1")
            wrap.pack(side="left", fill="x", expand=True)
            ent = tk.Entry(wrap, textvariable=var, show="•", font=("Segoe UI", 9), bg="#ffffff", bd=0)
            ent.pack(side="left", fill="x", expand=True, padx=6, pady=4)
            eye = tk.Label(wrap, text="👁", font=("Segoe UI", 9), bg="#ffffff", fg="#64748b", cursor="hand2", padx=5)
            eye.pack(side="right")
            eye.bind("<Button-1>", lambda e, w=ent: w.config(show="" if w.cget("show") == "•" else "•"))

        btn_row = tk.Frame(b, bg="#ffffff")
        btn_row.pack(fill="x", pady=(8, 0))
        tk.Button(
            btn_row,
            text="🛡️  Change Password",
            font=("Segoe UI", 9, "bold"),
            bg="#10b981",
            fg="#ffffff",
            bd=0,
            padx=12,
            pady=6,
            cursor="hand2",
            command=self._change_password,
        ).pack(side="right")

    def _change_password(self):
        curr_p = self.v_curr_pwd.get()
        new_p = self.v_new_pwd.get()
        conf_p = self.v_conf_pwd.get()

        if not curr_p or not new_p or not conf_p:
            messagebox.showwarning("Missing Fields", "Please fill in current, new, and confirm passwords.")
            return
        if new_p != conf_p:
            messagebox.showerror("Mismatch", "New password and confirm password do not match.")
            return
        if len(new_p) < 4:
            messagebox.showwarning("Weak Password", "New password must be at least 4 characters.")
            return

        ensure_settings_tables()
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        try:
            cur = conn.cursor()
            cur.execute("SELECT password_hash FROM users WHERE username = 'Admin'")
            row = cur.fetchone()
            stored_hash = row["password_hash"] if row else _hash_password("admin123")
            if _hash_password(curr_p) != stored_hash:
                messagebox.showerror("Incorrect Password", "Current password is incorrect.")
                return
            cur.execute("UPDATE users SET password_hash = ? WHERE username = 'Admin'", (_hash_password(new_p),))
            conn.commit()
        finally:
            conn.close()

        self.v_curr_pwd.set("")
        self.v_new_pwd.set("")
        self.v_conf_pwd.set("")
        self._flash_saved()
        messagebox.showinfo("Password Changed", "Your Admin password has been updated.")

    def _fill_inventory_card(self, card):
        b = card.body

        r1 = tk.Frame(b, bg="#ffffff")
        r1.pack(fill="x", pady=3)
        tk.Label(r1, text="Low Stock Alert Threshold", font=("Segoe UI", 9), bg="#ffffff", fg="#334155", anchor="w").pack(
            side="left"
        )
        ttk.Spinbox(r1, from_=1, to=500, textvariable=self.v_low_stock, width=9, font=("Segoe UI", 9)).pack(
            side="right", ipady=2
        )

        r2 = tk.Frame(b, bg="#ffffff")
        r2.pack(fill="x", pady=3)
        tk.Label(r2, text="Expiry Alert (Days Before)", font=("Segoe UI", 9), bg="#ffffff", fg="#334155", anchor="w").pack(
            side="left"
        )
        ttk.Spinbox(r2, from_=1, to=365, textvariable=self.v_expiry_days, width=9, font=("Segoe UI", 9)).pack(
            side="right", ipady=2
        )

        r3 = tk.Frame(b, bg="#ffffff")
        r3.pack(fill="x", pady=3)
        tk.Label(r3, text="Default Stock Unit", font=("Segoe UI", 9), bg="#ffffff", fg="#334155", anchor="w").pack(
            side="left"
        )
        ttk.Combobox(
            r3,
            textvariable=self.v_stock_unit,
            values=["Boxes", "Strips", "Tablets", "Bottles", "Units"],
            state="readonly",
            width=11,
            font=("Segoe UI", 9),
        ).pack(side="right", ipady=2)

        r4 = tk.Frame(b, bg="#ffffff")
        r4.pack(fill="x", pady=(8, 0))
        tk.Label(r4, text="🔔  Enable Low Stock Notifications", font=("Segoe UI", 9), bg="#ffffff", fg="#334155").pack(
            side="left"
        )
        ToggleSwitch(
            r4, self.v_low_stock_notif, on_toggle=lambda v: self._quick_save({"low_stock_notifications": int(v)})
        ).pack(side="right")

    def _fill_pharmacy_card(self, card):
        b = card.body
        row = tk.Frame(b, bg="#ffffff")
        row.pack(fill="x")

        logo_box = tk.Frame(
            row,
            bg="#f8fafc",
            width=96,
            height=108,
            highlightthickness=1,
            highlightbackground="#cbd5e1",
            cursor="hand2",
        )
        logo_box.pack(side="left", padx=(0, 12), anchor="n")
        logo_box.pack_propagate(False)

        self.logo_preview_lbl = tk.Label(
            logo_box,
            text="🏪\nUpload Logo\n(JPG, PNG)",
            font=("Segoe UI", 8),
            bg="#f8fafc",
            fg="#475569",
            cursor="hand2",
        )
        self.logo_preview_lbl.pack(fill="both", expand=True)
        logo_box.bind("<Button-1>", lambda e: self._pick_logo())
        self.logo_preview_lbl.bind("<Button-1>", lambda e: self._pick_logo())
        self._refresh_logo_preview()

        form = tk.Frame(row, bg="#ffffff")
        form.pack(side="left", fill="x", expand=True)

        p_fields = [
            ("Pharmacy Name", self.v_pharm_name),
            ("Address", self.v_pharm_addr),
            ("Contact Number", self.v_pharm_phone),
            ("GST Number", self.v_gst_num),
        ]
        for lbl, var in p_fields:
            r = tk.Frame(form, bg="#ffffff")
            r.pack(fill="x", pady=2)
            tk.Label(r, text=lbl, font=("Segoe UI", 9), bg="#ffffff", fg="#334155", width=13, anchor="w").pack(side="left")
            ttk.Entry(r, textvariable=var, font=("Segoe UI", 9)).pack(side="left", fill="x", expand=True, ipady=2)

        btn_row = tk.Frame(form, bg="#ffffff")
        btn_row.pack(fill="x", pady=(6, 0))
        tk.Button(
            btn_row,
            text="💾  Save Details",
            font=("Segoe UI", 9, "bold"),
            bg="#1d6fe8",
            fg="#ffffff",
            bd=0,
            padx=12,
            pady=5,
            cursor="hand2",
            command=self._save_pharmacy,
        ).pack(side="right")

    def _refresh_logo_preview(self):
        path = self.v_logo_path.get().strip()
        if path and os.path.exists(path):
            try:
                img = Image.open(path).convert("RGBA")
                img.thumbnail((86, 96), Image.Resampling.LANCZOS)
                self._logo_photo = ImageTk.PhotoImage(img)
                self.logo_preview_lbl.config(image=self._logo_photo, text="")
                return
            except Exception as e:
                print(f"Logo preview error: {e}")
        self._logo_photo = None
        self.logo_preview_lbl.config(image="", text="🏪\nUpload Logo\n(JPG, PNG)")

    def _pick_logo(self):
        file_path = filedialog.askopenfilename(
            title="Select Pharmacy Logo",
            filetypes=[("Image Files", "*.png *.jpg *.jpeg *.webp *.bmp"), ("All Files", "*.*")],
        )
        if not file_path:
            return
        os.makedirs(ASSETS_DIR, exist_ok=True)
        ext = os.path.splitext(file_path)[1].lower() or ".png"
        dest_path = os.path.join(ASSETS_DIR, f"pharmacy_logo{ext}")
        try:
            shutil.copy2(file_path, dest_path)
            saved_path = dest_path
        except Exception:
            saved_path = file_path

        self.v_logo_path.set(saved_path)
        save_settings_fields({"pharmacy_logo_path": saved_path})
        self._refresh_logo_preview()
        self._flash_saved()

    def _save_pharmacy(self):
        save_settings_fields(
            {
                "pharmacy_name": self.v_pharm_name.get().strip(),
                "pharmacy_address": self.v_pharm_addr.get().strip(),
                "pharmacy_phone": self.v_pharm_phone.get().strip(),
                "gst_number": self.v_gst_num.get().strip(),
                "pharmacy_logo_path": self.v_logo_path.get().strip(),
            }
        )
        self._flash_saved()
        messagebox.showinfo("Pharmacy Saved", "Pharmacy information has been updated.")

    def _fill_db_card(self, card):
        b = card.body
        status_box = tk.Frame(b, bg="#eefbf3", highlightthickness=1, highlightbackground="#bbf7d0", padx=10, pady=8)
        status_box.pack(fill="x")
        tk.Label(
            status_box, text="✓  Database Connected", font=("Segoe UI", 9, "bold"), bg="#eefbf3", fg="#15803d"
        ).pack(anchor="w")
        tk.Label(
            status_box, text="Database: PharmaFlowIMS", font=("Segoe UI", 8), bg="#eefbf3", fg="#334155"
        ).pack(anchor="w", padx=14)

        tk.Label(b, textvariable=self.v_last_backup, font=("Segoe UI", 8), bg="#ffffff", fg="#64748b").pack(
            anchor="w", pady=(8, 10)
        )

        b_row = tk.Frame(b, bg="#ffffff")
        b_row.pack(fill="x")
        tk.Button(
            b_row,
            text="⬇  Backup Now",
            font=("Segoe UI", 9, "bold"),
            bg="#1d6fe8",
            fg="#ffffff",
            bd=0,
            padx=8,
            pady=6,
            cursor="hand2",
            command=self._backup_db,
        ).pack(side="left", fill="x", expand=True, padx=(0, 4))

        tk.Button(
            b_row,
            text="⬆  Restore",
            font=("Segoe UI", 9, "bold"),
            bg="#eff6ff",
            fg="#1d6fe8",
            highlightthickness=1,
            highlightbackground="#93c5fd",
            bd=0,
            padx=8,
            pady=6,
            cursor="hand2",
            command=self._restore_db,
        ).pack(side="left", fill="x", expand=True, padx=(4, 0))

    def _backup_db(self):
        ensure_settings_tables()
        if not os.path.exists(DB_PATH):
            messagebox.showwarning("Database Missing", "SQLite database file was not found.")
            return
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        dest = os.path.join(BACKUP_DIR, f"pharmaflow_backup_{stamp}.db")
        shutil.copy2(DB_PATH, dest)
        formatted = datetime.now().strftime("%d %b %Y, %I:%M %p")
        self.v_last_backup.set(formatted)
        save_settings_fields({"last_backup_at": formatted})
        self._flash_saved()
        messagebox.showinfo("Backup Complete", f"Backup saved to:\n{dest}")

    def _restore_db(self):
        ensure_settings_tables()
        chosen = filedialog.askopenfilename(
            title="Select Backup Database File",
            initialdir=BACKUP_DIR,
            filetypes=[("SQLite Database", "*.db"), ("All Files", "*.*")],
        )
        if not chosen:
            return
        if not messagebox.askyesno("Confirm Restore", "Restoring a backup will overwrite current database records. Continue?"):
            return
        shutil.copy2(chosen, DB_PATH)
        self._flash_saved()
        messagebox.showinfo("Restore Complete", "Database restored from backup.")

    def _fill_sales_card(self, card):
        b = card.body

        r1 = tk.Frame(b, bg="#ffffff")
        r1.pack(fill="x", pady=3)
        tk.Label(r1, text="Invoice Prefix", font=("Segoe UI", 9), bg="#ffffff", fg="#334155", anchor="w").pack(side="left")
        ttk.Entry(r1, textvariable=self.v_inv_prefix, width=11, font=("Segoe UI", 9)).pack(side="right", ipady=2)

        r2 = tk.Frame(b, bg="#ffffff")
        r2.pack(fill="x", pady=3)
        tk.Label(r2, text="Currency", font=("Segoe UI", 9), bg="#ffffff", fg="#334155", anchor="w").pack(side="left")
        ttk.Combobox(
            r2, textvariable=self.v_currency, values=["₹ INR", "$ USD", "€ EUR"], state="readonly", width=9, font=("Segoe UI", 9)
        ).pack(side="right", ipady=2)

        r3 = tk.Frame(b, bg="#ffffff")
        r3.pack(fill="x", pady=3)
        tk.Label(r3, text="Default GST Rate", font=("Segoe UI", 9), bg="#ffffff", fg="#334155", anchor="w").pack(side="left")
        ttk.Combobox(
            r3, textvariable=self.v_gst_rate, values=["0%", "5%", "12%", "18%", "28%"], state="readonly", width=9, font=("Segoe UI", 9)
        ).pack(side="right", ipady=2)

        ttk.Checkbutton(b, text="Show Pharmacy Logo on Invoice", variable=self.v_show_logo).pack(anchor="w", pady=(6, 2))
        ttk.Checkbutton(b, text="Print Invoice Automatically", variable=self.v_auto_print).pack(anchor="w")

    def _fill_appearance_card(self, card):
        b = card.body

        r1 = tk.Frame(b, bg="#ffffff")
        r1.pack(fill="x", pady=3)
        tk.Label(r1, text="Theme", font=("Segoe UI", 9), bg="#ffffff", fg="#334155").pack(side="left")

        t_wrap = tk.Frame(r1, bg="#ffffff")
        t_wrap.pack(side="right")
        self.btn_light = tk.Button(
            t_wrap,
            text="☀ Light",
            font=("Segoe UI", 8, "bold"),
            bd=0,
            padx=7,
            pady=3,
            cursor="hand2",
            command=lambda: self._set_theme_mode("Light"),
        )
        self.btn_light.pack(side="left", padx=(0, 4))

        self.btn_dark = tk.Button(
            t_wrap,
            text="🌙 Dark",
            font=("Segoe UI", 8, "bold"),
            bd=0,
            padx=7,
            pady=3,
            cursor="hand2",
            command=lambda: self._set_theme_mode("Dark"),
        )
        self.btn_dark.pack(side="left")
        self._sync_theme_buttons()

        r2 = tk.Frame(b, bg="#ffffff")
        r2.pack(fill="x", pady=3)
        tk.Label(r2, text="Date Format", font=("Segoe UI", 9), bg="#ffffff", fg="#334155").pack(side="left")
        ttk.Combobox(
            r2,
            textvariable=self.v_date_fmt,
            values=["DD-MM-YYYY", "MM-DD-YYYY", "YYYY-MM-DD"],
            state="readonly",
            width=12,
            font=("Segoe UI", 9),
        ).pack(side="right", ipady=2)

        r3 = tk.Frame(b, bg="#ffffff")
        r3.pack(fill="x", pady=3)
        tk.Label(r3, text="Language", font=("Segoe UI", 9), bg="#ffffff", fg="#334155").pack(side="left")
        ttk.Combobox(
            r3,
            textvariable=self.v_language,
            values=["English", "Hindi"],
            state="readonly",
            width=12,
            font=("Segoe UI", 9),
        ).pack(side="right", ipady=2)

        r4 = tk.Frame(b, bg="#ffffff")
        r4.pack(fill="x", pady=(8, 0))
        tk.Label(r4, text="Enable Notifications", font=("Segoe UI", 9), bg="#ffffff", fg="#334155").pack(side="left")
        ToggleSwitch(r4, self.v_enable_notif, on_toggle=lambda v: self._quick_save({"enable_notifications": int(v)})).pack(
            side="right"
        )

    def _set_theme_mode(self, mode):
        self.v_theme_mode.set(mode)
        self._sync_theme_buttons()
        save_settings_fields({"theme_mode": mode})
        self._flash_saved()
        if callable(self.on_theme_change):
            self.on_theme_change(mode)

    def _sync_theme_buttons(self):
        is_light = self.v_theme_mode.get() != "Dark"
        self.btn_light.config(
            bg="#1d6fe8" if is_light else "#f1f5f9",
            fg="#ffffff" if is_light else "#475569",
        )
        self.btn_dark.config(
            bg="#1e293b" if not is_light else "#f1f5f9",
            fg="#ffffff" if not is_light else "#475569",
        )

    def _nav_module(self, mod_name):
        if callable(self.on_navigate):
            self.on_navigate(mod_name)

    def _handle_logout(self):
        if callable(self.on_logout):
            self.on_logout()


def render_settings_module(
    viewport,
    card_bg="#ffffff",
    text_muted="#64748b",
    on_logout=None,
    on_navigate=None,
    on_theme_change=None,
):
    for w in viewport.winfo_children():
        w.destroy()

    page = SettingsPage(
        viewport,
        on_theme_change=on_theme_change,
        on_logout=on_logout,
        on_navigate=on_navigate,
        embedded=True,
    )
    page.pack(fill="both", expand=True)
    return page

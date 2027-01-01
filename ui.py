# ui.py
import os
from datetime import datetime
import tkinter as tk
from tkinter import ttk, messagebox
from PIL import Image, ImageTk

from database import init_sqlite_database, self_heal_database
from dashboard import render_dashboard_view
from products import render_products_module
from categories import render_categories_module
from customers import render_customers_module
from suppliers import render_suppliers_module
from purchases import render_purchases_module
from sales import render_sales_module
from stock import render_stock_module
from reports import render_reports_module
from settings import render_settings_module, load_settings_data
from ai_assistant import render_ai_assistant_module


class PharmaFlowDashboard(tk.Tk):
    def __init__(self, db_connection=None):
        super().__init__()
        init_sqlite_database()
        self.db = db_connection
        self.title("PharmaFlow IMS - Inventory & Operations Dashboard")
        try:
            self.state("zoomed")
        except tk.TclError:
            self.geometry("1380x820")
        self.minsize(1200, 700)

        self.bg_dark = "#081c3a"
        self.viewport_bg = "#f4f7fb"
        self.card_bg = "#ffffff"
        self.accent_blue = "#0a84ff"
        self.text_muted = "#64748b"

        self.header_bg = "#e0f2fe"
        self.header_border = "#0284c7"

        self._marquee_after_id = None
        self._marquee_x = 12.0
        self.admin_avatar_photo = None

        self.configure(bg=self.viewport_bg)

        self.bg_label = tk.Label(self, bg=self.viewport_bg, bd=0)
        self.bg_label.place(x=0, y=0, relwidth=1, relheight=1)

        self.bg_path = os.path.join("assets", "pharma_hero.jpeg")
        if not os.path.exists(self.bg_path):
            self.bg_path = os.path.join("assets", "pharma_hero.png")

        self.original_bg = None
        self.bg_photo = None
        try:
            if os.path.exists(self.bg_path):
                self.original_bg = Image.open(self.bg_path)
        except Exception as e:
            print(f"Background error: {e}")

        self.build_layout()
        self.bind("<Configure>", self.redraw_background)

    def redraw_background(self, event):
        if event.widget is not self:
            return
        w, h = self.winfo_width(), self.winfo_height()
        if w < 10 or h < 10 or not self.original_bg:
            return
        try:
            img = self.original_bg.resize((w, h), Image.Resampling.LANCZOS)
            self.bg_photo = ImageTk.PhotoImage(img)
            self.bg_label.config(image=self.bg_photo)
        except Exception as e:
            print(f"Background resize error: {e}")

    def build_layout(self):
        self.create_sidebar()
        self.create_top_header()

        self.module_viewport = tk.Frame(self, bg=self.viewport_bg)
        self.module_viewport.place(x=240, y=65, relwidth=1, relheight=1, width=-240, height=-65)

        render_dashboard_view(
            self.module_viewport,
            self.card_bg,
            self.text_muted,
            on_navigate=self.handle_nav_click,
        )

    def create_sidebar(self):
        self.sidebar = tk.Frame(self, bg=self.bg_dark, width=240)
        self.sidebar.place(x=0, y=0, relheight=1, width=240)
        self.sidebar.pack_propagate(False)

        logo_frame = tk.Frame(self.sidebar, bg=self.bg_dark)
        logo_frame.pack(fill="x", padx=20, pady=20)
        tk.Label(logo_frame, text="💊", font=("Segoe UI", 22), bg=self.bg_dark, fg="#38bdf8").pack(
            side="left", padx=(0, 8)
        )

        title_box = tk.Frame(logo_frame, bg=self.bg_dark)
        title_box.pack(side="left")
        tk.Label(
            title_box, text="PharmaFlow IMS", font=("Segoe UI", 13, "bold"), bg=self.bg_dark, fg="#ffffff"
        ).pack(anchor="w")
        tk.Label(
            title_box, text="Self-Healing Ops", font=("Segoe UI", 8), bg=self.bg_dark, fg="#34d399"
        ).pack(anchor="w")

        nav_items = [
            ("🏠", "Dashboard"),
            ("📦", "Products"),
            ("📂", "Categories"),
            ("👥", "Customers"),
            ("🚚", "Suppliers"),
            ("📋", "Purchases"),
            ("🛒", "Sales"),
            ("📊", "Stock"),
            ("📈", "Reports"),
            ("⚙️", "Settings"),
            ("🤖", "AI Assistant"),
        ]

        self.nav_buttons = {}
        menu_frame = tk.Frame(self.sidebar, bg=self.bg_dark)
        menu_frame.pack(fill="x", padx=10, pady=10)

        for icon, name in nav_items:
            btn = tk.Button(
                menu_frame,
                text=f"   {icon}    {name}",
                font=("Segoe UI", 10),
                bg=self.bg_dark,
                fg="#cbd5e1",
                anchor="w",
                relief="flat",
                activebackground="#122e59",
                activeforeground="#ffffff",
                cursor="hand2",
                command=lambda n=name: self.handle_nav_click(n),
            )
            btn.pack(fill="x", ipady=8, ipadx=10, pady=2)
            self.nav_buttons[name] = btn

        self.set_active_nav("Dashboard")

    def set_active_nav(self, active_name):
        for name, btn in self.nav_buttons.items():
            if name == active_name:
                btn.config(bg=self.accent_blue, fg="#ffffff", font=("Segoe UI", 10, "bold"))
            else:
                btn.config(bg=self.bg_dark, fg="#cbd5e1", font=("Segoe UI", 10))

    def create_top_header(self):
        self.header = tk.Frame(self, bg=self.header_bg, height=65, highlightthickness=0)
        self.header.place(x=240, y=0, relwidth=1, width=-240, height=65)
        self.header.pack_propagate(False)

        # Bottom accent border strip along the header
        tk.Frame(self.header, bg=self.header_border, height=2).pack(side="bottom", fill="x")

        # Right controls (Date, Admin, Logout) packed first so marquee stops right before them
        right_container = tk.Frame(self.header, bg=self.header_bg)
        right_container.pack(side="right", padx=20, fill="y")

        date_pill = tk.Label(
            right_container,
            text=f"📅  {datetime.now().strftime('%d %b %Y')}",
            font=("Segoe UI", 9, "bold"),
            bg="#ffffff",
            fg="#0369a1",
            padx=12,
            pady=5,
        )
        date_pill.pack(side="left", padx=(0, 8), pady=13)

        self.admin_pill = tk.Label(
            right_container,
            text="👤  Admin ▾",
            font=("Segoe UI", 9, "bold"),
            bg="#dbeafe",
            fg="#1e3a8a",
            padx=10,
            pady=4,
            cursor="hand2",
        )
        self.admin_pill.pack(side="left", padx=(0, 8), pady=13)
        self.admin_pill.bind("<Button-1>", lambda e: self.handle_nav_click("Settings"))

        tk.Button(
            right_container,
            text="🚪  Logout",
            font=("Segoe UI", 9, "bold"),
            bg="#fee2e2",
            fg="#b91c1c",
            activebackground="#fecaca",
            activeforeground="#991b1b",
            relief="flat",
            cursor="hand2",
            command=self.handle_logout,
        ).pack(side="left", pady=13, ipadx=10, ipady=4)

        # Marquee canvas on the left, ending right before right_container
        self.marquee_canvas = tk.Canvas(
            self.header,
            bg=self.header_bg,
            height=63,
            bd=0,
            highlightthickness=0,
        )
        self.marquee_canvas.pack(side="left", fill="both", expand=True, padx=(16, 6))

        self._marquee_text_id = self.marquee_canvas.create_text(
            12,
            32,
            text="✨  Welcome, Admin",
            font=("Segoe UI", 11, "bold"),
            fill="#0f172a",
            anchor="w",
        )
        self.refresh_admin_avatar()
        self._start_welcome_marquee()

    def refresh_admin_avatar(self, image_path=None):
        path = (image_path or "").strip()
        admin_label = "Admin"
        try:
            cfg = load_settings_data() or {}
            if not path:
                path = (cfg.get("admin_avatar_path") or "").strip()
            saved_name = (cfg.get("admin_name") or "").strip()
            if saved_name:
                admin_label = saved_name
        except Exception:
            pass

        if not hasattr(self, "admin_pill") or not self.admin_pill.winfo_exists():
            return

        if path and os.path.exists(path):
            try:
                img = Image.open(path).convert("RGBA").resize((24, 24), Image.Resampling.LANCZOS)
                self.admin_avatar_photo = ImageTk.PhotoImage(img)
                self.admin_pill.config(
                    image=self.admin_avatar_photo,
                    text=f"  {admin_label} ▾",
                    compound="left",
                )
                return
            except Exception as e:
                print(f"Admin avatar error: {e}")

        self.admin_avatar_photo = None
        self.admin_pill.config(image="", text=f"👤  {admin_label} ▾", compound="none")

    def _start_welcome_marquee(self):
        if self._marquee_after_id is not None:
            try:
                self.after_cancel(self._marquee_after_id)
            except Exception:
                pass
            self._marquee_after_id = None

        self._marquee_x = 10.0
        self._step_welcome_marquee()

    def _step_welcome_marquee(self):
        if not self.winfo_exists():
            return
        try:
            if not self.marquee_canvas.winfo_exists():
                return
        except tk.TclError:
            return

        cw = self.marquee_canvas.winfo_width()
        if cw < 20:
            self._marquee_after_id = self.after(60, self._step_welcome_marquee)
            return

        bbox = self.marquee_canvas.bbox(self._marquee_text_id)
        text_w = (bbox[2] - bbox[0]) if bbox else 140

        self._marquee_x += 2.2
        # Disappear cleanly right before reaching the right edge (just before Date & Logout)
        if self._marquee_x >= (cw - 8):
            self._marquee_x = -float(text_w)

        self.marquee_canvas.coords(self._marquee_text_id, self._marquee_x, 32)
        # Hide once its left or right edge passes the right boundary so it clips cleanly
        if self._marquee_x + text_w > cw:
            self.marquee_canvas.itemconfigure(self._marquee_text_id, state="hidden")
        else:
            self.marquee_canvas.itemconfigure(self._marquee_text_id, state="normal")

        self._marquee_after_id = self.after(25, self._step_welcome_marquee)

    def handle_nav_click(self, module_name):
        self_heal_database()
        self.set_active_nav(module_name)
        self.refresh_admin_avatar()

        if module_name == "Dashboard":
            render_dashboard_view(
                self.module_viewport,
                self.card_bg,
                self.text_muted,
                on_navigate=self.handle_nav_click,
            )
        elif module_name == "Products":
            render_products_module(
                self.module_viewport,
                self.card_bg,
                self.text_muted,
                lambda: self.handle_nav_click("Dashboard"),
            )
        elif module_name == "Categories":
            render_categories_module(
                self.module_viewport,
                self.card_bg,
                self.text_muted,
                lambda: self.handle_nav_click("Dashboard"),
            )
        elif module_name == "Customers":
            render_customers_module(
                self.module_viewport,
                self.card_bg,
                self.text_muted,
                on_navigate=self.handle_nav_click,
                on_logout=self.handle_logout,
            )
        elif module_name == "Suppliers":
            render_suppliers_module(
                self.module_viewport,
                self.card_bg,
                self.text_muted,
                lambda: self.handle_nav_click("Dashboard"),
            )
        elif module_name == "Purchases":
            render_purchases_module(
                self.module_viewport,
                self.card_bg,
                self.text_muted,
                on_navigate=self.handle_nav_click,
                on_logout=self.handle_logout,
            )
        elif module_name == "Sales":
            render_sales_module(
                self.module_viewport,
                self.card_bg,
                self.text_muted,
                on_navigate=self.handle_nav_click,
                on_logout=self.handle_logout,
            )
        elif module_name == "Stock":
            render_stock_module(
                self.module_viewport,
                self.card_bg,
                self.text_muted,
                on_navigate=self.handle_nav_click,
                on_logout=self.handle_logout,
            )
        elif module_name == "Reports":
            render_reports_module(
                self.module_viewport,
                self.card_bg,
                self.text_muted,
                on_navigate=self.handle_nav_click,
                on_logout=self.handle_logout,
            )
        elif module_name == "Settings":
            render_settings_module(
                self.module_viewport,
                self.card_bg,
                self.text_muted,
                on_logout=self.handle_logout,
                on_navigate=self.handle_nav_click,
            )
        elif module_name == "AI Assistant":
            render_ai_assistant_module(
                self.module_viewport,
                self.card_bg,
                self.text_muted,
                on_navigate=self.handle_nav_click,
                on_logout=self.handle_logout,
            )

    def handle_logout(self):
        if messagebox.askyesno("Logout", "Are you sure you want to log out?"):
            if self._marquee_after_id is not None:
                try:
                    self.after_cancel(self._marquee_after_id)
                except Exception:
                    pass
                self._marquee_after_id = None
            self.destroy()
            from login import PharmaFlowLogin

            app = PharmaFlowLogin(lambda: PharmaFlowDashboard().mainloop())
            app.mainloop()

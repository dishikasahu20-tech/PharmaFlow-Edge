import math
import os
import sqlite3
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "pharmaflow.db")


def _query_db_insights(user_text: str) -> str:
    """Queries pharmaflow.db for live inventory, sales, purchases, and medicine insights."""
    q = user_text.strip().lower()
    if not os.path.exists(DB_PATH):
        return (
            "I couldn't find pharmaflow.db in the project folder yet, so I'm running in offline helper mode. "
            "Once your database is connected, ask me about low stock, sales totals, purchases, or specific medicines!"
        )

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        cur = conn.cursor()

        # Fetch low-stock threshold from app_settings if available
        threshold = 10
        try:
            cur.execute("SELECT low_stock_threshold FROM app_settings WHERE id = 1")
            r = cur.fetchone()
            if r and r[0] is not None:
                threshold = int(r[0])
        except sqlite3.Error:
            pass

        if any(k in q for k in ("low stock", "alert", "reorder", "shortage", "out of stock")):
            cur.execute(
                "SELECT product_name, stock_qty, price FROM products WHERE stock_qty <= ? ORDER BY stock_qty ASC",
                (max(threshold, 50),),
            )
            rows = cur.fetchall()
            if not rows:
                return f"All medicines are well stocked above your threshold ({threshold} units)."
            lines = [f"• {r['product_name']} — {r['stock_qty']} units left (₹{float(r['price']):,.2f})" for r in rows[:8]]
            return f"Here are the medicines needing restock attention (threshold ≤ {threshold}):\n\n" + "\n".join(lines)

        if any(k in q for k in ("sale", "revenue", "invoice", "sold", "earning")):
            cur.execute("SELECT COUNT(*) AS cnt, COALESCE(SUM(total_amount), 0) AS tot FROM sales_header")
            s = cur.fetchone()
            cnt = int(s["cnt"] or 0)
            tot = float(s["tot"] or 0.0)
            if cnt == 0:
                return "No live sales bills are recorded in sales_header yet. Create a bill in the Sales module and I'll track it here!"
            return f"Live Sales Summary:\n• Total Invoices: {cnt}\n• Total Sales Revenue: ₹ {tot:,.2f}"

        if any(k in q for k in ("purchase", "supplier", "order", "po")):
            cur.execute("SELECT COUNT(*) AS cnt, COALESCE(SUM(total_amount), 0) AS tot FROM purchase_header")
            p = cur.fetchone()
            cur.execute("SELECT COUNT(*) FROM suppliers")
            sup_cnt = int(cur.fetchone()[0] or 0)
            return (
                f"Live Purchase & Supplier Summary:\n"
                f"• Active Suppliers: {sup_cnt}\n"
                f"• Recorded Purchase Orders: {int(p['cnt'] or 0)}\n"
                f"• Total Purchase Spend: ₹ {float(p['tot'] or 0.0):,.2f}"
            )

        if any(k in q for k in ("summary", "overview", "status", "report", "stock", "inventory", "how many")):
            cur.execute("SELECT COUNT(*) AS cnt, COALESCE(SUM(stock_qty), 0) AS units, COALESCE(SUM(stock_qty * price), 0) AS val FROM products")
            pr = cur.fetchone()
            cur.execute("SELECT COUNT(*) FROM categories")
            cat_cnt = int(cur.fetchone()[0] or 0)
            cur.execute("SELECT COUNT(*) FROM customers")
            cust_cnt = int(cur.fetchone()[0] or 0)
            return (
                f"PharmaFlow Live Inventory Snapshot:\n"
                f"• Total Medicines: {int(pr['cnt'] or 0)} across {cat_cnt} categories\n"
                f"• Total Stock Units: {int(pr['units'] or 0):,} units\n"
                f"• Estimated Stock Value: ₹ {float(pr['val'] or 0.0):,.2f}\n"
                f"• Registered Customers: {cust_cnt}"
            )

        # Search matching product names directly
        cur.execute("SELECT product_name, price, stock_qty FROM products")
        all_prods = cur.fetchall()
        matches = [
            r for r in all_prods
            if any(word in r["product_name"].lower() for word in q.split() if len(word) >= 3)
        ]
        if matches:
            lines = [
                f"• {m['product_name']} — Price: ₹{float(m['price']):,.2f} | Available Stock: {int(m['stock_qty'] or 0)} units"
                for m in matches[:6]
            ]
            return "I found these matching medicines in your catalog:\n\n" + "\n".join(lines)

        return (
            "I searched your PharmaFlow database! Try asking me:\n"
            "• \"Show low stock medicines\"\n"
            "• \"Give me an inventory summary\"\n"
            "• \"Check Paracetamol or Amoxicillin stock\"\n"
            "• \"Show total sales and purchases\""
        )
    except sqlite3.Error as exc:
        return f"Database lookup note: {exc}"
    finally:
        conn.close()


class DancingPharmaBot(tk.Canvas):
    """Animated dancing capsule-robot mascot with LED face, antenna, and musical notes."""

    def __init__(self, parent, width=230, height=235, bg="#eef5ff", **kwargs):
        super().__init__(parent, width=width, height=height, bg=bg, highlightthickness=0, bd=0, **kwargs)
        self.w = width
        self.h = height
        self._phase = 0.0
        self._thinking = False
        self._running = True
        self._animate()

    def set_thinking(self, state: bool):
        self._thinking = state

    def _animate(self):
        if not self._running or not self.winfo_exists():
            return
        self._phase += 0.24 if self._thinking else 0.13
        self._draw_frame()
        self.after(35, self._animate)

    def _draw_frame(self):
        self.delete("all")
        cx = self.w // 2
        cy = self.h // 2 + 8

        # Smooth dance bounce + sway
        bounce = math.sin(self._phase * 2.0) * (9 if self._thinking else 6)
        sway = math.cos(self._phase) * (10 if self._thinking else 7)
        arm_swing = math.sin(self._phase * 2.0) * 18

        bx = cx + sway
        by = cy + bounce

        # Floor shadow (scales inversely with jump height)
        shadow_r = max(24, 44 - int(bounce * 1.2))
        self.create_oval(
            cx - shadow_r, self.h - 24, cx + shadow_r, self.h - 10,
            fill="#cbd5e1", outline=""
        )

        # Glowing aura ring behind bot
        pulse = math.sin(self._phase * 2.0) * 4
        self.create_oval(
            bx - 64 - pulse, by - 64 - pulse, bx + 64 + pulse, by + 64 + pulse,
            outline="#93c5fd", width=2, dash=(4, 4)
        )

        # Dancing legs / feet
        left_foot_y = by + 56 + math.sin(self._phase * 2.0) * 5
        right_foot_y = by + 56 - math.sin(self._phase * 2.0) * 5
        self.create_line(bx - 16, by + 40, bx - 20, left_foot_y, fill="#1e3a8a", width=6, capstyle="round")
        self.create_line(bx + 16, by + 40, bx + 20, right_foot_y, fill="#1e3a8a", width=6, capstyle="round")
        self.create_oval(bx - 30, left_foot_y - 4, bx - 10, left_foot_y + 8, fill="#0a84ff", outline="#1d4ed8", width=1.5)
        self.create_oval(bx + 10, right_foot_y - 4, bx + 30, right_foot_y + 8, fill="#0a84ff", outline="#1d4ed8", width=1.5)

        # Dancing arms
        la_y = by + 4 - arm_swing
        ra_y = by + 4 + arm_swing
        self.create_line(bx - 36, by + 6, bx - 62, la_y, fill="#1d6fe8", width=6, capstyle="round")
        self.create_line(bx + 36, by + 6, bx + 62, ra_y, fill="#1d6fe8", width=6, capstyle="round")
        self.create_oval(bx - 69, la_y - 7, bx - 55, la_y + 7, fill="#38bdf8", outline="#0284c7", width=1.5)
        self.create_oval(bx + 55, ra_y - 7, bx + 69, ra_y + 7, fill="#38bdf8", outline="#0284c7", width=1.5)

        # Capsule-Bot Body (Top blue medical dome + bottom white capsule shell)
        self.create_arc(
            bx - 38, by - 46, bx + 38, by + 30,
            start=0, extent=180, fill="#0a84ff", outline="#1d4ed8", width=2
        )
        self.create_arc(
            bx - 38, by - 26, bx + 38, by + 48,
            start=180, extent=180, fill="#ffffff", outline="#93c5fd", width=2
        )
        self.create_rectangle(bx - 38, by - 8, bx + 38, by + 12, fill="#ffffff", outline="")
        self.create_line(bx - 38, by - 8, bx - 38, by + 12, fill="#93c5fd", width=2)
        self.create_line(bx + 38, by - 8, bx + 38, by + 12, fill="#93c5fd", width=2)

        # Medical Plus Emblem on chest
        self.create_rectangle(bx - 4, by + 16, bx + 4, by + 34, fill="#10b981", outline="")
        self.create_rectangle(bx - 13, by + 22, bx + 13, by + 28, fill="#10b981", outline="")

        # Antenna with glowing orb
        ant_tip_x = bx + math.sin(self._phase * 2.0) * 6
        self.create_line(bx, by - 46, ant_tip_x, by - 66, fill="#1d6fe8", width=3)
        orb_col = "#f59e0b" if self._thinking else "#10b981"
        self.create_oval(ant_tip_x - 6, by - 72, ant_tip_x + 6, by - 60, fill=orb_col, outline="#ffffff", width=1.5)

        # Digital Visor Face
        self.create_rectangle(bx - 26, by - 32, bx + 26, by - 10, fill="#081c3a", outline="#38bdf8", width=1.5)

        # Blinking eyes + happy smile
        blink = (int(self._phase * 4) % 22) == 0
        if blink:
            self.create_line(bx - 17, by - 22, bx - 7, by - 22, fill="#38bdf8", width=2)
            self.create_line(bx + 7, by - 22, bx + 17, by - 22, fill="#38bdf8", width=2)
        else:
            self.create_oval(bx - 17, by - 26, bx - 8, by - 17, fill="#38bdf8", outline="")
            self.create_oval(bx + 8, by - 26, bx + 17, by - 17, fill="#38bdf8", outline="")

        self.create_arc(bx - 9, by - 22, bx + 9, by - 13, start=200, extent=140, style="arc", outline="#34d399", width=2)

        # Floating music / sparkle notes around dancing robot
        note_y1 = by - 44 - abs(math.sin(self._phase)) * 10
        note_y2 = by - 38 - abs(math.cos(self._phase)) * 10
        self.create_text(bx - 56, note_y1, text="♪", font=("Segoe UI", 12, "bold"), fill="#1d6fe8")
        self.create_text(bx + 58, note_y2, text="✦", font=("Segoe UI", 11, "bold"), fill="#10b981")


class AIAssistantPage(tk.Frame):
    """Intelligent Pharmacy Chatbot with animated dancing PharmaBot."""

    QUICK_PROMPTS = [
        "⚠️ Low Stock Alerts",
        "📊 Inventory Summary",
        "🛒 Total Sales Revenue",
        "📥 Purchases & Suppliers",
        "💊 Search Paracetamol",
    ]

    def __init__(self, parent, on_navigate=None, on_logout=None, embedded=False):
        super().__init__(parent, bg="#f4f7fb")
        self.on_navigate = on_navigate
        self.on_logout = on_logout
        self.embedded = embedded

        self.v_input = tk.StringVar()
        self.v_status = tk.StringVar(value="●  PharmaBot ")
        self.bot_canvas = None

        self._build_ui()
        self._append_bot_message(
            "Hello Admin! I'm PharmaBot, your intelligent pharmacy assistant.\n"
            "Ask me anything about medicines, stock alerts, sales invoices, purchases, or general pharmacy operations!"
        )

    def _build_ui(self):
        if not self.embedded:
            top_bar = tk.Frame(self, bg="#ffffff", height=54, highlightthickness=1, highlightbackground="#e2e8f0")
            top_bar.pack(fill="x", side="top")
            top_bar.pack_propagate(False)

            right_hdr = tk.Frame(top_bar, bg="#ffffff")
            right_hdr.pack(side="right", padx=22)
            tk.Label(right_hdr, text=f"📅  {datetime.now().strftime('%d %b %Y')}", font=("Segoe UI", 9, "bold"), bg="#ffffff", fg="#334155").pack(side="left", padx=12)
            tk.Label(right_hdr, text="|", font=("Segoe UI", 10), bg="#ffffff", fg="#cbd5e1").pack(side="left", padx=4)
            tk.Label(right_hdr, text="👤  Admin ▾", font=("Segoe UI", 9, "bold"), bg="#ffffff", fg="#1e293b").pack(side="left", padx=12)

        body = tk.Frame(self, bg="#f4f7fb")
        body.pack(fill="both", expand=True)

        if not self.embedded:
            self._build_left_sidebar(body)

        pad_x = 18 if self.embedded else 22
        pad_y = 14 if self.embedded else 16
        main_area = tk.Frame(body, bg="#f4f7fb")
        main_area.pack(side="left", fill="both", expand=True, padx=pad_x, pady=pad_y)

        # Header Banner
        banner = tk.Frame(main_area, bg="#f4f7fb")
        banner.pack(fill="x", pady=(0, 12))

        left = tk.Frame(banner, bg="#f4f7fb")
        left.pack(side="left")

        icon_box = tk.Frame(left, bg="#e0ecff", width=44, height=44, highlightthickness=1, highlightbackground="#bfdbfe")
        icon_box.pack(side="left", padx=(0, 12))
        icon_box.pack_propagate(False)
        tk.Label(icon_box, text="🤖", font=("Segoe UI", 18), bg="#e0ecff", fg="#1d6fe8").place(relx=0.5, rely=0.5, anchor="center")

        title_col = tk.Frame(left, bg="#f4f7fb")
        title_col.pack(side="left")
        tk.Label(title_col, text="PharmaFlow AI Assistant", font=("Segoe UI", 17, "bold"), bg="#f4f7fb", fg="#0f172a").pack(anchor="w")
        tk.Label(title_col, text="Smart pharmacy search, live inventory insights & instant Q&A", font=("Segoe UI", 9), bg="#f4f7fb", fg="#64748b").pack(anchor="w")

        tk.Label(
            banner,
            textvariable=self.v_status,
            font=("Segoe UI", 9, "bold"),
            bg="#dcfce7",
            fg="#15803d",
            padx=14,
            pady=7,
            highlightthickness=1,
            highlightbackground="#86efac",
        ).pack(side="right")

        # Main Split: Left Dancing Robot Showcase Card + Right Interactive Chat Card
        split = tk.Frame(main_area, bg="#f4f7fb")
        split.pack(fill="both", expand=True)
        split.columnconfigure(0, weight=2, uniform="aicol")
        split.columnconfigure(1, weight=5, uniform="aicol")
        split.rowconfigure(0, weight=1)

        # Left Mascot Stage Card
        stage_card = tk.Frame(split, bg="#ffffff", highlightthickness=1, highlightbackground="#e2e8f0", padx=16, pady=16)
        stage_card.grid(row=0, column=0, sticky="nsew", padx=(0, 10))

        stage_hdr = tk.Frame(stage_card, bg="#eef5ff", highlightthickness=1, highlightbackground="#bfdbfe", padx=12, pady=10)
        stage_hdr.pack(fill="x")
        tk.Label(stage_hdr, text="PharmaBot v2.0", font=("Segoe UI", 11, "bold"), bg="#eef5ff", fg="#0f172a").pack(anchor="w")
        tk.Label(stage_hdr, text="Pharmacy & Inventory Agent", font=("Segoe UI", 8), bg="#eef5ff", fg="#1d6fe8").pack(anchor="w")

        bot_wrap = tk.Frame(stage_card, bg="#eef5ff", highlightthickness=1, highlightbackground="#dbeafe", pady=8)
        bot_wrap.pack(fill="x", pady=12)
        self.bot_canvas = DancingPharmaBot(bot_wrap, width=230, height=230, bg="#eef5ff")
        self.bot_canvas.pack(anchor="center")

        tk.Label(stage_card, text="Quick Smart Searches", font=("Segoe UI", 9, "bold"), bg="#ffffff", fg="#334155").pack(anchor="w", pady=(2, 6))
        for prompt in self.QUICK_PROMPTS:
            tk.Button(
                stage_card,
                text=prompt,
                font=("Segoe UI", 8, "bold"),
                bg="#f8fafc",
                fg="#1e293b",
                activebackground="#e0ecff",
                activeforeground="#1d6fe8",
                highlightthickness=1,
                highlightbackground="#e2e8f0",
                anchor="w",
                bd=0,
                padx=10,
                pady=6,
                cursor="hand2",
                command=lambda p=prompt: self._send_message(p),
            ).pack(fill="x", pady=2)

        # Right Chat Workspace Card
        chat_card = tk.Frame(split, bg="#ffffff", highlightthickness=1, highlightbackground="#e2e8f0", padx=16, pady=14)
        chat_card.grid(row=0, column=1, sticky="nsew", padx=(8, 0))

        c_hdr = tk.Frame(chat_card, bg="#ffffff")
        c_hdr.pack(fill="x", pady=(0, 8))
        tk.Label(c_hdr, text="💬  Ask Anything About Your Pharmacy", font=("Segoe UI", 11, "bold"), bg="#ffffff", fg="#0f172a").pack(side="left")

        tk.Button(
            c_hdr,
            text="Clear Chat",
            font=("Segoe UI", 8, "bold"),
            bg="#f1f5f9",
            fg="#475569",
            bd=0,
            padx=10,
            pady=4,
            cursor="hand2",
            command=self._clear_chat,
        ).pack(side="right")

        # Scrollable Chat History
        msg_wrap = tk.Frame(chat_card, bg="#f8fafc", highlightthickness=1, highlightbackground="#e2e8f0")
        msg_wrap.pack(fill="both", expand=True, pady=(0, 10))

        self.chat_canvas = tk.Canvas(msg_wrap, bg="#f8fafc", highlightthickness=0, bd=0)
        v_scroll = ttk.Scrollbar(msg_wrap, orient="vertical", command=self.chat_canvas.yview)
        self.chat_canvas.configure(yscrollcommand=v_scroll.set)
        v_scroll.pack(side="right", fill="y")
        self.chat_canvas.pack(side="left", fill="both", expand=True)

        self.msg_container = tk.Frame(self.chat_canvas, bg="#f8fafc", padx=12, pady=10)
        self.chat_win = self.chat_canvas.create_window((0, 0), window=self.msg_container, anchor="nw")
        self.msg_container.bind("<Configure>", lambda e: self.chat_canvas.configure(scrollregion=self.chat_canvas.bbox("all")))
        self.chat_canvas.bind("<Configure>", lambda e: self.chat_canvas.itemconfig(self.chat_win, width=e.width))

        # Search / Question Input Bar
        input_row = tk.Frame(chat_card, bg="#ffffff")
        input_row.pack(fill="x")

        entry_box = tk.Frame(input_row, bg="#f8fafc", highlightthickness=1, highlightbackground="#cbd5e1")
        entry_box.pack(side="left", fill="x", expand=True, padx=(0, 8))
        tk.Label(entry_box, text="🔍", font=("Segoe UI", 10), bg="#f8fafc", fg="#1d6fe8", padx=8).pack(side="left")

        self.ent_query = tk.Entry(entry_box, textvariable=self.v_input, font=("Segoe UI", 10), bg="#f8fafc", fg="#0f172a", bd=0)
        self.ent_query.pack(side="left", fill="x", expand=True, pady=8)
        self.ent_query.bind("<Return>", lambda e: self._send_message())

        tk.Button(
            input_row,
            text="Ask PharmaBot  ➤",
            font=("Segoe UI", 9, "bold"),
            bg="#1d6fe8",
            fg="#ffffff",
            activebackground="#155ec7",
            activeforeground="#ffffff",
            bd=0,
            padx=18,
            pady=9,
            cursor="hand2",
            command=self._send_message,
        ).pack(side="right")

    def _build_left_sidebar(self, parent):
        sidebar = tk.Frame(parent, bg="#081c3a", width=215)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        brand = tk.Frame(sidebar, bg="#081c3a")
        brand.pack(fill="x", padx=18, pady=(18, 16))
        tk.Label(brand, text="💊  PharmaFlow IMS", font=("Segoe UI", 12, "bold"), bg="#081c3a", fg="#ffffff").pack(anchor="w")

        modules = [
            ("🏠", "Dashboard"), ("📦", "Products"), ("🏷️", "Categories"),
            ("👥", "Customers"), ("🚚", "Suppliers"), ("📄", "Purchases"),
            ("🛒", "Sales"), ("📦", "Stock"), ("📊", "Reports"),
            ("⚙️", "Settings"), ("🤖", "AI Assistant"),
        ]
        for icon, label in modules:
            is_active = label == "AI Assistant"
            tk.Button(
                sidebar,
                text=f"  {icon}   {label}",
                font=("Segoe UI", 10, "bold" if is_active else "normal"),
                bg="#0a84ff" if is_active else "#081c3a",
                fg="#ffffff" if is_active else "#cbd5e1",
                anchor="w",
                bd=0,
                padx=18,
                pady=8,
                cursor="hand2",
                command=lambda m=label: self._nav_module(m),
            ).pack(fill="x", pady=1)

    def _append_user_message(self, text: str):
        row = tk.Frame(self.msg_container, bg="#f8fafc")
        row.pack(fill="x", pady=5)

        bubble = tk.Frame(row, bg="#1d6fe8", padx=12, pady=8)
        bubble.pack(side="right", anchor="e")
        tk.Label(
            bubble,
            text=text,
            font=("Segoe UI", 9),
            bg="#1d6fe8",
            fg="#ffffff",
            justify="left",
            wraplength=460,
        ).pack(anchor="e")
        self._scroll_bottom()

    def _append_bot_message(self, text: str):
        row = tk.Frame(self.msg_container, bg="#f8fafc")
        row.pack(fill="x", pady=5)

        badge = tk.Label(row, text="🤖", font=("Segoe UI", 11), bg="#dbeafe", fg="#1d6fe8", width=3, height=1)
        badge.pack(side="left", anchor="n", padx=(0, 8), pady=2)

        bubble = tk.Frame(row, bg="#ffffff", highlightthickness=1, highlightbackground="#dbeafe", padx=12, pady=9)
        bubble.pack(side="left", anchor="w")
        tk.Label(
            bubble,
            text=text,
            font=("Segoe UI", 9),
            bg="#ffffff",
            fg="#0f172a",
            justify="left",
            wraplength=500,
        ).pack(anchor="w")
        self._scroll_bottom()

    def _scroll_bottom(self):
        self.chat_canvas.update_idletasks()
        self.chat_canvas.yview_moveto(1.0)

    def _send_message(self, preset: str = None):
        query = (preset if preset is not None else self.v_input.get()).strip()
        if not query:
            return
        if preset is None:
            self.v_input.set("")

        self._append_user_message(query)
        self.v_status.set("●  PharmaBot Thinking & Dancing...")
        if self.bot_canvas:
            self.bot_canvas.set_thinking(True)

        def reply():
            answer = _query_db_insights(query)
            if self.winfo_exists():
                self._append_bot_message(answer)
                self.v_status.set("●  PharmaBot ")
                if self.bot_canvas:
                    self.bot_canvas.set_thinking(False)

        self.after(380, reply)

    def _clear_chat(self):
        for w in self.msg_container.winfo_children():
            w.destroy()
        self._append_bot_message("Chat cleared! Ask me anything about your pharmacy inventory, sales, or medicines.")

    def _nav_module(self, mod_name):
        if callable(self.on_navigate):
            self.on_navigate(mod_name)
        else:
            messagebox.showinfo("Navigation", f"Selected module: {mod_name}", parent=self)


def render_ai_assistant_module(viewport, card_bg="#ffffff", text_muted="#64748b", theme=None, on_navigate=None, on_logout=None):
    for w in viewport.winfo_children():
        w.destroy()
    page = AIAssistantPage(viewport, on_navigate=on_navigate, on_logout=on_logout, embedded=True)
    page.pack(fill="both", expand=True)
    return page


if __name__ == "__main__":
    root = tk.Tk()
    root.title("PharmaFlow IMS - AI Assistant")
    root.geometry("1380x820")
    root.minsize(1100, 680)
    app = AIAssistantPage(root, embedded=False)
    app.pack(fill="both", expand=True)
    root.mainloop()

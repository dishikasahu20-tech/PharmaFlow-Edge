# suppliers.py
import os
import sqlite3
import tkinter as tk
from tkinter import ttk, messagebox
from database import get_db_connection


def seed_suppliers_if_empty():
    """Safely ensures the suppliers table exists, has all required columns, and seeds reference data."""
    conn = get_db_connection()
    if not conn:
        return

    try:
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS suppliers (
                supplier_id INTEGER PRIMARY KEY AUTOINCREMENT,
                supplier_name TEXT NOT NULL,
                phone TEXT,
                address TEXT,
                rating REAL DEFAULT 5.0,
                status TEXT DEFAULT 'Active'
            )
        """)
        conn.commit()

        # Check if status or rating columns are missing in an existing table and add them
        cursor.execute("PRAGMA table_info(suppliers)")
        columns = [row[1] for row in cursor.fetchall()]
        if 'status' not in columns:
            cursor.execute("ALTER TABLE suppliers ADD COLUMN status TEXT DEFAULT 'Active'")
            conn.commit()
        if 'rating' not in columns:
            cursor.execute("ALTER TABLE suppliers ADD COLUMN rating REAL DEFAULT 5.0")
            conn.commit()

        cursor.execute("SELECT COUNT(*) FROM suppliers")
        if cursor.fetchone()[0] == 0:
            initial_suppliers = [
                ("Novartis Global Logistics", "+1 (800) 555-0199", "New Jersey, USA", 4.9, "Active"),
                ("Pfizer Supply Chain Corp", "+1 (800) 555-0144", "New York, USA", 4.8, "Active"),
                ("Bayer Healthcare Direct", "+1 (800) 555-0177", "California, USA", 5.0, "Verified"),
                ("AstraZeneca Express", "+1 (800) 555-0211", "Cambridge, UK", 4.7, "Pending"),
                ("Sanofi Distribution Ltd", "+1 (800) 555-0322", "Paris, France", 4.9, "Active"),
                ("Merck Supply Partners", "+1 (800) 555-0455", "Darmstadt, Germany", 4.6, "Active")
            ]
            cursor.executemany("""
                INSERT INTO suppliers (supplier_name, phone, address, rating, status) 
                VALUES (?, ?, ?, ?, ?)
            """, initial_suppliers)
            conn.commit()
    except Exception as e:
        print(f"Supplier DB seeding error: {e}")
    finally:
        conn.close()


def render_suppliers_module(viewport, card_bg="#ffffff", text_muted="#64748b", refresh_callback=None):
    seed_suppliers_if_empty()

    for w in viewport.winfo_children():
        w.destroy()

    # Master Container with Light Background
    container = tk.Frame(viewport, bg="#f8fafc")
    container.pack(fill="both", expand=True, padx=20, pady=15)

    # 1. Top Header Card with Add Supplier Button
    top_card = tk.Frame(container, bg=card_bg, highlightthickness=1, highlightbackground="#cbd5e1")
    top_card.pack(fill="x", pady=(0, 10))
    tc_inner = tk.Frame(top_card, bg=card_bg)
    tc_inner.pack(fill="x", padx=20, pady=12)

    title_box = tk.Frame(tc_inner, bg=card_bg)
    title_box.pack(side="left", anchor="w")
    tk.Label(title_box, text="🚚  Supplier Management", font=("Segoe UI", 15, "bold"), bg=card_bg, fg="#0f172a").pack(
        anchor="w")
    tk.Label(title_box, text="Monitor vendor contacts, addresses, and shipments", font=("Segoe UI", 8), bg=card_bg,
             fg=text_muted).pack(anchor="w", pady=(1, 0))

    def open_add_supplier_dialog():
        dialog = tk.Toplevel(viewport)
        dialog.title("Add New Supplier")
        dialog.geometry("400x380")
        dialog.configure(bg="#ffffff")
        dialog.grab_set()

        tk.Label(dialog, text="Register New Supplier", font=("Segoe UI", 12, "bold"), bg="#ffffff", fg="#0f172a").pack(
            pady=15)

        form_frame = tk.Frame(dialog, bg="#ffffff")
        form_frame.pack(fill="both", expand=True, padx=20)

        tk.Label(form_frame, text="Supplier Name *", font=("Segoe UI", 9), bg="#ffffff", fg="#475569").pack(anchor="w")
        e_name = ttk.Entry(form_frame, font=("Segoe UI", 9), width=40)
        e_name.pack(fill="x", pady=(2, 10))

        tk.Label(form_frame, text="Phone Number *", font=("Segoe UI", 9), bg="#ffffff", fg="#475569").pack(anchor="w")
        e_phone = ttk.Entry(form_frame, font=("Segoe UI", 9), width=40)
        e_phone.pack(fill="x", pady=(2, 10))

        tk.Label(form_frame, text="Address / Location", font=("Segoe UI", 9), bg="#ffffff", fg="#475569").pack(
            anchor="w")
        e_addr = ttk.Entry(form_frame, font=("Segoe UI", 9), width=40)
        e_addr.pack(fill="x", pady=(2, 15))

        def save_supplier():
            name = e_name.get().strip()
            phone = e_phone.get().strip()
            addr = e_addr.get().strip() or "Local"

            if not name or not phone:
                messagebox.showerror("Validation Error", "Supplier Name and Phone Number are required!", parent=dialog)
                return

            conn = get_db_connection()
            if conn:
                try:
                    cursor = conn.cursor()
                    cursor.execute("""
                        INSERT INTO suppliers (supplier_name, phone, address, rating, status)
                        VALUES (?, ?, ?, ?, ?)
                    """, (name, phone, addr, 5.0, "Active"))
                    conn.commit()
                    messagebox.showinfo("Success", "Supplier added successfully!", parent=dialog)
                    dialog.destroy()
                    render_suppliers_module(viewport, card_bg, text_muted, refresh_callback)
                except Exception as ex:
                    messagebox.showerror("Database Error", f"Could not save supplier: {ex}", parent=dialog)
                finally:
                    conn.close()

        tk.Button(form_frame, text="Save Supplier", font=("Segoe UI", 9, "bold"), bg="#0284c7", fg="#ffffff",
                  relief="flat", command=save_supplier).pack(fill="x", ipady=6)

    tk.Button(tc_inner, text="+ Add Supplier", font=("Segoe UI", 9, "bold"), bg="#0284c7", fg="#ffffff", relief="flat",
              cursor="hand2", command=open_add_supplier_dialog).pack(side="right", anchor="e")

    # 2. Main Workspace Split: Left Filter Controls & Right 3-Column Grid Cards
    workspace = tk.Frame(container, bg="#f8fafc")
    workspace.pack(fill="both", expand=True, pady=(5, 0))

    # --- LEFT CONTROL & FILTER PANEL (Mockup Match) ---
    left_panel = tk.Frame(workspace, bg=card_bg, highlightthickness=1, highlightbackground="#cbd5e1", width=250)
    left_panel.pack_propagate(False)
    left_panel.pack(side="left", fill="y", padx=(0, 15))

    tk.Label(left_panel, text="Filter Suppliers", font=("Segoe UI", 10, "bold"), bg=card_bg, fg="#0f172a").pack(
        anchor="w", padx=15, pady=(15, 10))

    # Search Entry
    search_entry = ttk.Entry(left_panel, font=("Segoe UI", 9))
    search_entry.pack(fill="x", padx=15, pady=(0, 10), ipady=3)
    search_entry.insert(0, "🔍 Search suppliers...")
    search_entry.config(foreground="#94a3b8")

    def on_search_in(e):
        if search_entry.get() == "🔍 Search suppliers...":
            search_entry.delete(0, tk.END)
            search_entry.config(foreground="#0f172a")

    def on_search_out(e):
        if not search_entry.get().strip():
            search_entry.insert(0, "🔍 Search suppliers...")
            search_entry.config(foreground="#94a3b8")

    search_entry.bind("<FocusIn>", on_search_in)
    search_entry.bind("<FocusOut>", on_search_out)

    # 3 Radio Buttons
    radio_var = tk.StringVar(value="All")
    tk.Radiobutton(left_panel, text="All Suppliers", variable=radio_var, value="All", bg=card_bg, font=("Segoe UI", 9),
                   anchor="w", command=lambda: load_grid_cards()).pack(anchor="w", padx=15, pady=2)
    tk.Radiobutton(left_panel, text="Verified Only", variable=radio_var, value="Verified", bg=card_bg,
                   font=("Segoe UI", 9), anchor="w", command=lambda: load_grid_cards()).pack(anchor="w", padx=15,
                                                                                             pady=2)
    tk.Radiobutton(left_panel, text="Pending Approval", variable=radio_var, value="Pending", bg=card_bg,
                   font=("Segoe UI", 9), anchor="w", command=lambda: load_grid_cards()).pack(anchor="w", padx=15,
                                                                                             pady=2)

    # Divider
    ttk.Separator(left_panel, orient="horizontal").pack(fill="x", padx=15, pady=10)

    # 5 Checkboxes
    chk_vars = [tk.IntVar(value=1) for _ in range(5)]
    chk_labels = ["Pharma Wholesale", "Biomedical & Vaccines", "OTC & Diagnostics", "Clinical Research",
                  "Direct Supply"]
    for idx, c_lbl in enumerate(chk_labels):
        tk.Checkbutton(left_panel, text=c_lbl, variable=chk_vars[idx], bg=card_bg, font=("Segoe UI", 9),
                       anchor="w").pack(anchor="w", padx=15, pady=2)

    # Filter Pills Container
    pills_frame = tk.Frame(left_panel, bg=card_bg)
    pills_frame.pack(fill="x", padx=15, pady=10)

    pill1 = tk.Frame(pills_frame, bg="#f1f5f9", height=26, width=95)
    pill1.pack(side="left", padx=(0, 4))
    pill1.pack_propagate(False)
    tk.Label(pill1, text="Filter 1", font=("Segoe UI", 8, "bold"), bg="#f1f5f9", fg="#64748b").pack(expand=True)

    pill2 = tk.Frame(pills_frame, bg="#0284c7", height=26, width=95)
    pill2.pack(side="left", padx=(4, 0))
    pill2.pack_propagate(False)
    tk.Label(pill2, text="Active", font=("Segoe UI", 8, "bold"), bg="#0284c7", fg="#ffffff").pack(expand=True)

    # Rating Slider Section
    tk.Label(left_panel, text="Rating Range", font=("Segoe UI", 8, "bold"), bg=card_bg, fg=text_muted).pack(anchor="w",
                                                                                                            padx=15,
                                                                                                            pady=(5, 0))
    rating_slider = ttk.Scale(left_panel, from_=0, to=5, orient="horizontal")
    rating_slider.set(5)
    rating_slider.pack(fill="x", padx=15, pady=5)

    # Bottom Apply Button
    tk.Button(left_panel, text="Apply Filters", font=("Segoe UI", 9, "bold"), bg="#0284c7", fg="#ffffff", relief="flat",
              command=lambda: load_grid_cards()).pack(side="bottom", fill="x", padx=15, pady=15, ipady=6)

    # --- RIGHT SCROLLABLE GRID CONTAINER ---
    right_container = tk.Frame(workspace, bg="#f8fafc")
    right_container.pack(side="right", fill="both", expand=True)

    canvas = tk.Canvas(right_container, bg="#f8fafc", highlightthickness=0)
    scrollbar = ttk.Scrollbar(right_container, orient="vertical", command=canvas.yview)
    grid_scroll_frame = tk.Frame(canvas, bg="#f8fafc")

    grid_scroll_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
    canvas_window = canvas.create_window((0, 0), window=grid_scroll_frame, anchor="nw")

    canvas.bind("<Configure>", lambda e: canvas.itemconfig(canvas_window, width=e.width))
    canvas.configure(yscrollcommand=scrollbar.set)

    canvas.pack(side="left", fill="both", expand=True)
    scrollbar.pack(side="right", fill="y")

    def load_grid_cards(*args):
        for w in grid_scroll_frame.winfo_children():
            w.destroy()

        query_text = search_entry.get().strip()
        if query_text == "🔍 Search suppliers...":
            query_text = ""

        selected_radio = radio_var.get()

        conn = get_db_connection()
        suppliers = []
        if conn:
            try:
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()
                sql = "SELECT * FROM suppliers WHERE 1=1"
                params = []

                if query_text:
                    sql += " AND (supplier_name LIKE ? OR phone LIKE ? OR address LIKE ?)"
                    params.extend([f"%{query_text}%", f"%{query_text}%", f"%{query_text}%"])

                if selected_radio != "All":
                    sql += " AND status = ?"
                    params.append(selected_radio)

                cursor.execute(sql, params)
                suppliers = cursor.fetchall()
            finally:
                conn.close()

        if not suppliers:
            tk.Label(grid_scroll_frame, text="No matching suppliers found.", font=("Segoe UI", 10), bg="#f8fafc",
                     fg=text_muted).pack(pady=40)
            return

        # Configure 3 Columns Grid
        for c in range(3):
            grid_scroll_frame.grid_columnconfigure(c, weight=1, uniform="supp_col")

        row_idx = 0
        col_idx = 0

        for supp in suppliers:
            card = tk.Frame(grid_scroll_frame, bg=card_bg, highlightthickness=1, highlightbackground="#cbd5e1")
            card.grid(row=row_idx, column=col_idx, padx=6, pady=6, sticky="nsew")

            card_inner = tk.Frame(card, bg=card_bg)
            card_inner.pack(fill="both", expand=True, padx=14, pady=14)

            top_row = tk.Frame(card_inner, bg=card_bg)
            top_row.pack(fill="x", pady=(0, 8))

            avatar = tk.Canvas(top_row, width=36, height=36, bg=card_bg, highlightthickness=0)
            avatar.pack(side="left")
            avatar.create_oval(2, 2, 34, 34, fill="#d3e3fd", outline="")
            supp_name = supp["supplier_name"] if "supplier_name" in supp.keys() else "Supplier"
            initial = supp_name[0] if supp_name else "S"
            avatar.create_text(18, 18, text=initial, font=("Segoe UI", 11, "bold"), fill="#1e293b")

            status_val = supp["status"] if "status" in supp.keys() and supp["status"] else "Active"
            badge_bg = "#e6f4ea" if status_val in ["Active", "Verified"] else "#fce8e6"
            badge_fg = "#1e8e3e" if status_val in ["Active", "Verified"] else "#d93025"
            tk.Label(top_row, text=f" • {status_val} ", font=("Segoe UI", 8, "bold"), bg=badge_bg, fg=badge_fg).pack(
                side="right")

            bullets_frame = tk.Frame(card_inner, bg=card_bg)
            bullets_frame.pack(fill="x", pady=4)

            items = [
                ("Supplier:", supp_name),
                ("Phone:", supp["phone"] if "phone" in supp.keys() else "N/A"),
                ("Address:", supp["address"] if "address" in supp.keys() else "N/A")
            ]

            for label_key, val_text in items:
                b_row = tk.Frame(bullets_frame, bg=card_bg)
                b_row.pack(fill="x", pady=2)

                dot = tk.Canvas(b_row, width=8, height=8, bg=card_bg, highlightthickness=0)
                dot.pack(side="left", padx=(0, 6))
                dot.create_oval(1, 1, 7, 7, fill="#1e88e5", outline="")

                tk.Label(b_row, text=f"{label_key} {val_text or 'N/A'}", font=("Segoe UI", 9), bg=card_bg, fg="#1e293b",
                         anchor="w").pack(side="left", fill="x", expand=True)

            bot_row = tk.Frame(card_inner, bg=card_bg)
            bot_row.pack(fill="x", pady=(10, 0))

            def view_details(s=supp):
                s_name = s["supplier_name"] if "supplier_name" in s.keys() else "N/A"
                s_phone = s["phone"] if "phone" in s.keys() else "N/A"
                s_addr = s["address"] if "address" in s.keys() else "N/A"
                messagebox.showinfo("Supplier Details", f"Supplier Name: {s_name}\nPhone: {s_phone}\nAddress: {s_addr}")

            tk.Button(bot_row, text="Details", font=("Segoe UI", 8, "bold"), bg="#f1f5f9", fg="#475569", relief="flat",
                      command=view_details).pack(side="left", fill="x", expand=True, padx=(0, 4), ipady=4)
            phone_val = supp["phone"] if "phone" in supp.keys() else ""
            tk.Button(bot_row, text="📞", font=("Segoe UI", 8), bg="#e8f0fe", fg="#1a73e8", relief="flat",
                      command=lambda p=phone_val: messagebox.showinfo("Call", f"Dialing {p}")).pack(side="left", padx=2,
                                                                                                    ipadx=6, ipady=4)
            s_id_val = supp["supplier_id"] if "supplier_id" in supp.keys() else 1
            tk.Button(bot_row, text="⚙️", font=("Segoe UI", 8), bg="#fce8e6", fg="#d93025", relief="flat",
                      command=lambda s_id=s_id_val: delete_supplier(s_id)).pack(side="left", padx=(2, 0), ipadx=6,
                                                                                ipady=4)

            col_idx += 1
            if col_idx >= 3:
                col_idx = 0
                row_idx += 1

    def delete_supplier(s_id):
        if messagebox.askyesno("Delete", "Are you sure you want to delete this supplier?"):
            conn = get_db_connection()
            if conn:
                try:
                    cursor = conn.cursor()
                    cursor.execute("DELETE FROM suppliers WHERE supplier_id = ?", (s_id,))
                    conn.commit()
                    load_grid_cards()
                finally:
                    conn.close()

    search_entry.bind("<KeyRelease>", load_grid_cards)
    load_grid_cards()
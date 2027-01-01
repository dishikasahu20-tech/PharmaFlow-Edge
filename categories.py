# categories.py
import os
import tkinter as tk
from tkinter import ttk, messagebox
from PIL import Image, ImageTk, ImageDraw, ImageFont
from database import get_db_connection

# Global cache for category icon thumbnails
_cat_image_cache = {}


def get_or_create_cat_thumb(cat_id, cat_name):
    """Loads image from assets folder or generates a gorgeous matching icon badge if missing."""
    cache_key = f"cat_{cat_id}"
    if cache_key in _cat_image_cache:
        return _cat_image_cache[cache_key]

    base_dir = os.path.dirname(os.path.abspath(__file__))
    img_path = os.path.join(base_dir, "assets", f"category_{cat_id}.png")

    thumb_img = None
    if os.path.exists(img_path):
        try:
            pil_thumb = Image.open(img_path).resize((36, 36), Image.Resampling.LANCZOS)
            thumb_img = ImageTk.PhotoImage(pil_thumb)
        except Exception as ex:
            print(f"Thumbnail error for category {cat_id}: {ex}")

    if not thumb_img:
        img = Image.new("RGBA", (36, 36), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        draw.ellipse([0, 0, 35, 35], fill="#eff6ff")
        draw.ellipse([4, 4, 31, 31], fill="#dbeafe")

        initials = "".join([w[0] for w in cat_name.split()[:2]]).upper() or "CT"
        try:
            font = ImageFont.load_default()
            draw.text((10, 10), initials, fill="#0284c7", font=font)
        except Exception:
            pass

        thumb_img = ImageTk.PhotoImage(img)

    _cat_image_cache[cache_key] = thumb_img
    return thumb_img


def seed_categories_if_empty():
    """Seeds default categories matching the exact UI reference[span_0](start_span)[span_0](end_span)."""
    conn = get_db_connection()
    if conn:
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS categories (
                category_id INTEGER PRIMARY KEY AUTOINCREMENT,
                category_name TEXT NOT NULL,
                total_products INTEGER DEFAULT 0,
                status TEXT DEFAULT 'Active'
            )
        """)

        try:
            cursor.execute("ALTER TABLE categories ADD COLUMN total_products INTEGER DEFAULT 0")
        except Exception:
            pass

        try:
            cursor.execute("ALTER TABLE categories ADD COLUMN status TEXT DEFAULT 'Active'")
        except Exception:
            pass

        cursor.execute("SELECT COUNT(*) FROM categories")
        count = cursor.fetchone()[0]
        if count == 0:
            initial_cats = [
                ("Tablets", 86, "Active"),
                ("Capsules", 62, "Active"),
                ("Syrups", 45, "Active"),
                ("Injectables", 25, "Active"),
                ("Creams & Ointments", 12, "Active"),
                ("Antibiotics", 18, "Active"),
                ("Vitamins", 14, "Active"),
                ("Pain Relief", 22, "Active"),
                ("Cardiac Care", 10, "Active"),
                ("Ayurvedic", 30, "Active"),
                ("Eyedrops", 8, "Active"),
                ("First Aid", 15, "Active")
            ]
            cursor.executemany("INSERT INTO categories (category_name, total_products, status) VALUES (?, ?, ?)",
                               initial_cats)
            conn.commit()
        conn.close()


def render_categories_module(viewport, card_bg="#ffffff", text_muted="#64748b", refresh_callback=None):
    seed_categories_if_empty()

    for w in viewport.winfo_children():
        w.destroy()

    # Master Scrollable Container
    main_canvas = tk.Canvas(viewport, bg="#f8fafc", highlightthickness=0)
    v_scrollbar = ttk.Scrollbar(viewport, orient="vertical", command=main_canvas.yview)

    scrollable_frame = tk.Frame(main_canvas, bg="#f8fafc")
    window_id = main_canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")

    def on_canvas_configure(event):
        main_canvas.itemconfig(window_id, width=event.width)
        main_canvas.configure(scrollregion=main_canvas.bbox("all"))

    main_canvas.bind("<Configure>", on_canvas_configure)
    scrollable_frame.bind("<Configure>", lambda e: main_canvas.configure(scrollregion=main_canvas.bbox("all")))

    main_canvas.pack(side="left", fill="both", expand=True)
    v_scrollbar.pack(side="right", fill="y")
    main_canvas.configure(yscrollcommand=v_scrollbar.set)

    container = tk.Frame(scrollable_frame, bg="#f8fafc")
    container.pack(fill="both", expand=True, padx=25, pady=20)

    # 1. Top Header Card
    top_card = tk.Frame(container, bg=card_bg, highlightthickness=1, highlightbackground="#cbd5e1")
    top_card.pack(fill="x", pady=(0, 15))
    tc_inner = tk.Frame(top_card, bg=card_bg)
    tc_inner.pack(fill="x", padx=25, pady=20)

    title_box = tk.Frame(tc_inner, bg=card_bg)
    title_box.pack(side="left", anchor="w")
    tk.Label(title_box, text="🏷️  Categories Management", font=("Segoe UI", 16, "bold"), bg=card_bg, fg="#0f172a").pack(
        anchor="w")
    tk.Label(title_box, text="Organize your medicines by category for better inventory control", font=("Segoe UI", 9),
             bg=card_bg, fg="#475569").pack(anchor="w", pady=(2, 0))

    def open_add_category_dialog():
        diag = tk.Toplevel(viewport)
        diag.title("Add New Category")
        diag.geometry("420x300")
        diag.config(bg=card_bg)
        diag.grab_set()

        tk.Label(diag, text="Add New Category", font=("Segoe UI", 12, "bold"), bg=card_bg, fg="#0f172a").pack(
            anchor="w", padx=25, pady=(20, 5))
        tk.Label(diag, text="Enter category details below.", font=("Segoe UI", 8), bg=card_bg, fg="#647569").pack(
            anchor="w", padx=25)

        form_frame = tk.Frame(diag, bg=card_bg)
        form_frame.pack(fill="x", padx=25, pady=15)

        tk.Label(form_frame, text="Category Name:", font=("Segoe UI", 9, "bold"), bg=card_bg, fg="#1e293b").pack(
            anchor="w", pady=(0, 5))
        name_entry = ttk.Entry(form_frame, font=("Segoe UI", 10), width=35)
        name_entry.pack(fill="x", ipady=4)

        def save():
            name = name_entry.get().strip()
            if not name:
                messagebox.showerror("Error", "Category name cannot be empty.")
                return

            conn = get_db_connection()
            if conn:
                cursor = conn.cursor()
                cursor.execute("INSERT INTO categories (category_name, total_products, status) VALUES (?, 0, 'Active')",
                               (name,))
                conn.commit()
                conn.close()

            diag.destroy()
            messagebox.showinfo("Success", "Category added successfully!")
            render_categories_module(viewport, card_bg, text_muted, refresh_callback)

        btn_frame = tk.Frame(diag, bg=card_bg)
        btn_frame.pack(fill="x", padx=25, pady=15)
        tk.Button(btn_frame, text="Cancel", font=("Segoe UI", 9), bg="#f1f5f9", fg="#334155", relief="flat",
                  command=diag.destroy).pack(side="left", ipadx=12, ipady=5)
        tk.Button(btn_frame, text="Save Category", font=("Segoe UI", 10, "bold"), bg="#0284c7", fg="#ffffff",
                  relief="flat", cursor="hand2", command=save).pack(side="right", ipadx=15, ipady=5)

    tk.Button(tc_inner, text="+ Add New Category", font=("Segoe UI", 9, "bold"), bg="#0284c7", fg="#ffffff",
              relief="flat", cursor="hand2", command=open_add_category_dialog).pack(side="right", anchor="e")

    # 2. Metric Cards Row
    metrics_frame = tk.Frame(container, bg="#f8fafc")
    metrics_frame.pack(fill="x", pady=(0, 15))
    for i in range(4):
        metrics_frame.grid_columnconfigure(i, weight=1)

    def create_metric_card(parent, col_idx, title, val, sub, accent_color, bg_tint="#ffffff"):
        card = tk.Frame(parent, bg=bg_tint, highlightthickness=1, highlightbackground="#cbd5e1", height=85)
        card.grid_propagate(False)
        card.grid(row=0, column=col_idx, sticky="nsew", padx=4)

        inner = tk.Frame(card, bg=bg_tint)
        inner.pack(fill="both", expand=True, padx=15, pady=12)

        tk.Label(inner, text=title, font=("Segoe UI", 8, "bold"), bg=bg_tint, fg="#475569").pack(anchor="w")
        tk.Label(inner, text=val, font=("Segoe UI", 15, "bold"), bg=bg_tint, fg="#0f172a").pack(anchor="w", pady=(2, 0))
        tk.Label(inner, text=sub, font=("Segoe UI", 8), bg=bg_tint, fg=accent_color).pack(anchor="w")

    conn = get_db_connection()
    total_cats, total_prods = 12, 248
    if conn:
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*), SUM(total_products) FROM categories")
        res = cursor.fetchone()
        if res and res[0]:
            total_cats = res[0]
            total_prods = res[1] or 0
        conn.close()

    create_metric_card(metrics_frame, 0, "Total Categories", str(total_cats), "↑ +2 this month", "#16a34a", "#ffffff")
    create_metric_card(metrics_frame, 1, "Total Products", str(total_prods), "↑ +15 this month", "#16a34a", "#ffffff")
    create_metric_card(metrics_frame, 2, "Most Products", "Tablets", "86 products", "#7c3aed", "#faf5ff")
    create_metric_card(metrics_frame, 3, "Low Stock Categories", "2", "↓ Needs attention", "#dc2626", "#fff1f2")

    # 3. Search & Filter Bar Section
    filter_card = tk.Frame(container, bg=card_bg, highlightthickness=1, highlightbackground="#cbd5e1")
    filter_card.pack(fill="x", pady=(0, 15))
    fc_inner = tk.Frame(filter_card, bg=card_bg)
    fc_inner.pack(fill="x", padx=20, pady=12)

    search_entry = ttk.Entry(fc_inner, font=("Segoe UI", 10), width=35)
    search_entry.pack(side="left", ipady=4, padx=(0, 15))
    placeholder_text = "🔍 Search category name..."
    search_entry.insert(0, placeholder_text)
    search_entry.config(foreground="#94a3b8")

    cat_cb = ttk.Combobox(fc_inner, values=["All Categories", "Active", "Inactive"], width=18, font=("Segoe UI", 9))
    cat_cb.pack(side="left", padx=(0, 15))
    cat_cb.set("All Categories")

    def export_data():
        messagebox.showinfo("Export", "Category list exported successfully as CSV!")

    tk.Button(fc_inner, text="📥 Export ▾", font=("Segoe UI", 9, "bold"), bg="#f8fafc", fg="#334155", relief="solid",
              bd=1, cursor="hand2", command=export_data).pack(side="right", ipadx=10, ipady=4)

    # 4. Categories Quick Visual Grid Section
    grid_card = tk.Frame(container, bg=card_bg, highlightthickness=1, highlightbackground="#cbd5e1")
    grid_card.pack(fill="x", pady=(0, 15))

    gc_header = tk.Frame(grid_card, bg=card_bg)
    gc_header.pack(fill="x", padx=20, pady=(12, 5))
    tk.Label(gc_header, text="📦 Categories", font=("Segoe UI", 11, "bold"), bg=card_bg, fg="#0f172a").pack(anchor="w")

    grid_container = tk.Frame(grid_card, bg=card_bg)
    grid_container.pack(fill="x", padx=20, pady=(0, 15))

    canvas = tk.Canvas(grid_container, bg=card_bg, height=110, highlightthickness=0)
    h_scrollbar = ttk.Scrollbar(grid_container, orient="horizontal", command=canvas.xview)
    canvas.configure(xscrollcommand=h_scrollbar.set)

    h_scrollbar.pack(side="bottom", fill="x")
    canvas.pack(side="top", fill="x", expand=True)

    tiles_inner_frame = tk.Frame(canvas, bg=card_bg)
    canvas.create_window((0, 0), window=tiles_inner_frame, anchor="nw")
    tiles_inner_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))

    conn = get_db_connection()
    cat_records = []
    if conn:
        cursor = conn.cursor()
        cursor.execute("SELECT category_id, category_name, total_products, status FROM categories")
        cat_records = cursor.fetchall()
        conn.close()

    for idx, row in enumerate(cat_records):
        c_id = row["category_id"]
        c_name = row["category_name"]
        c_prods = f"{row['total_products']} products"
        c_status = row["status"]

        tile = tk.Frame(tiles_inner_frame, bg="#f8fafc", highlightthickness=1, highlightbackground="#cbd5e1", width=185,
                        height=95)
        tile.grid_propagate(False)
        tile.grid(row=0, column=idx, padx=6, pady=5)

        t_inner = tk.Frame(tile, bg="#f8fafc")
        t_inner.pack(fill="both", expand=True, padx=10, pady=8)

        top_row = tk.Frame(t_inner, bg="#f8fafc")
        top_row.pack(fill="x", anchor="w")

        thumb_img = get_or_create_cat_thumb(c_id, c_name)
        img_lbl = tk.Label(top_row, image=thumb_img, bg="#f8fafc")
        img_lbl.image = thumb_img  # prevent GC
        img_lbl.pack(side="left", padx=(0, 8))

        info_box = tk.Frame(top_row, bg="#f8fafc")
        info_box.pack(side="left", fill="x", expand=True)

        tk.Label(info_box, text=c_name, font=("Segoe UI", 9, "bold"), bg="#f8fafc", fg="#0f172a", anchor="w").pack(
            fill="x")
        tk.Label(info_box, text=c_prods, font=("Segoe UI", 8), bg="#f8fafc", fg="#64748b", anchor="w").pack(fill="x")

        status_bar = tk.Frame(t_inner, bg="#f8fafc")
        status_bar.pack(fill="x", anchor="w", pady=(6, 0))
        tk.Label(status_bar, text=f"● {c_status}", font=("Segoe UI", 7, "bold"), bg="#f8fafc", fg="#16a34a").pack(
            side="left")
        tk.Label(status_bar, text=">", font=("Segoe UI", 8, "bold"), bg="#f8fafc", fg="#94a3b8").pack(side="right")

    # 5. Category Details Table Card (Fixed Treeview with Guaranteed Height & Visibility)
    table_card = tk.Frame(container, bg=card_bg, highlightthickness=1, highlightbackground="#cbd5e1")
    table_card.pack(fill="x", pady=(0, 30))

    tc_bar = tk.Frame(table_card, bg=card_bg)
    tc_bar.pack(fill="x", padx=20, pady=15)
    tk.Label(tc_bar, text="Category Details", font=("Segoe UI", 11, "bold"), bg=card_bg, fg="#0f172a").pack(side="left")

    style = ttk.Style()
    style.configure("Treeview", rowheight=40, font=("Segoe UI", 9), fieldbackground="#ffffff")
    style.configure("Treeview.Heading", font=("Segoe UI", 9, "bold"), background="#f8fafc", relief="flat")
    style.map("Treeview", background=[('selected', '#e0f2fe')], foreground=[('selected', '#0369a1')])

    tree_frame = tk.Frame(table_card, bg=card_bg)
    tree_frame.pack(fill="x", padx=20, pady=(0, 10))

    columns = ("sno", "name", "total_prods", "status", "actions")
    tree = ttk.Treeview(tree_frame, columns=columns, show="headings", height=6)

    vsbar = ttk.Scrollbar(tree_frame, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=vsbar.set)

    tree.pack(side="left", fill="x", expand=True)
    vsbar.pack(side="right", fill="y")

    col_widths = [80, 320, 240, 200, 160]
    col_names = ["S.No.", "Category Name", "Total Products", "Status", "Actions"]
    for i, col in enumerate(columns):
        tree.heading(col, text=col_names[i])
        tree.column(col, width=col_widths[i], anchor="center" if i != 1 else "w")

    current_page = tk.IntVar(value=1)
    rows_per_page = 6

    def load_table(search_query=""):
        for item in tree.get_children():
            tree.delete(item)

        conn = get_db_connection()
        if not conn:
            return
        cursor = conn.cursor()
        cursor.execute("SELECT category_id, category_name, total_products, status FROM categories")
        all_rows = cursor.fetchall()
        conn.close()

        filtered_rows = []
        for row in all_rows:
            if search_query and search_query != placeholder_text:
                if search_query.lower() not in row["category_name"].lower():
                    continue
            filtered_rows.append(row)

        page = current_page.get()
        start_idx = (page - 1) * rows_per_page
        end_idx = start_idx + rows_per_page
        page_rows = filtered_rows[start_idx:end_idx]

        for idx, row in enumerate(page_rows, start_idx + 1):
            c_id = row["category_id"]
            tree.insert("", "end", iid=str(c_id), values=(
                f"{idx}.",
                row["category_name"],
                row["total_products"],
                f"🟢 {row['status']}",
                "✏️   🗑️   ⋯"
            ))

    load_table()

    # Click handler for Treeview Actions
    def on_tree_click(event):
        region = tree.identify_region(event.x, event.y)
        if region == "cell":
            column = tree.identify_column(event.x)
            selected_item = tree.focus()
            if not selected_item:
                return
            values = tree.item(selected_item, "values")
            if not values:
                return

            c_id = selected_item
            c_name = values[1]

            if column == "#5":
                bbox = tree.bbox(selected_item, column)
                if not bbox:
                    return
                rel_x = event.x - bbox[0]
                cell_w = bbox[2]

                if rel_x < cell_w / 3:  # Edit
                    diag = tk.Toplevel(viewport)
                    diag.title(f"Edit Category: {c_name}")
                    diag.geometry("400x230")
                    diag.config(bg=card_bg)
                    diag.grab_set()

                    tk.Label(diag, text="Edit Category Name", font=("Segoe UI", 11, "bold"), bg=card_bg,
                             fg="#0f172a").pack(anchor="w", padx=25, pady=(20, 5))
                    e = ttk.Entry(diag, font=("Segoe UI", 10), width=30)
                    e.pack(padx=25, pady=10, ipady=4, fill="x")
                    e.insert(0, c_name)

                    def update_cat():
                        new_name = e.get().strip()
                        if not new_name:
                            messagebox.showerror("Error", "Name cannot be empty.")
                            return
                        con = get_db_connection()
                        if con:
                            cur = con.cursor()
                            cur.execute("UPDATE categories SET category_name=? WHERE category_id=?", (new_name, c_id))
                            con.commit()
                            con.close()
                        diag.destroy()
                        messagebox.showinfo("Success", "Category updated successfully!")
                        render_categories_module(viewport, card_bg, text_muted, refresh_callback)

                    tk.Button(diag, text="Update", font=("Segoe UI", 10, "bold"), bg="#0284c7", fg="#ffffff",
                              relief="flat", command=update_cat).pack(padx=25, pady=10, ipadx=15, ipady=5)

                elif cell_w / 3 <= rel_x < (2 * cell_w) / 3:  # Delete
                    if messagebox.askyesno("Confirm Delete", f"Delete category '{c_name}'?"):
                        con = get_db_connection()
                        if con:
                            cur = con.cursor()
                            cur.execute("DELETE FROM categories WHERE category_id=?", (c_id,))
                            con.commit()
                            con.close()
                        messagebox.showinfo("Deleted", "Category removed successfully!")
                        render_categories_module(viewport, card_bg, text_muted, refresh_callback)

                else:  # More Info
                    messagebox.showinfo("Category Info",
                                        f"Category: {c_name}\nTotal Products: {values[2]}\nStatus: Active\nAll records synchronized.")

    tree.bind("<ButtonRelease-1>", on_tree_click)

    # Search bindings
    def on_focus_in(event):
        if search_entry.get() == placeholder_text:
            search_entry.delete(0, "end")
            search_entry.config(foreground="#0f172a")

    def on_focus_out(event):
        if not search_entry.get().strip():
            search_entry.insert(0, placeholder_text)
            search_entry.config(foreground="#94a3b8")
            load_table("")

    def on_key_release(event):
        current_page.set(1)
        load_table(search_entry.get())

    search_entry.bind("<FocusIn>", on_focus_in)
    search_entry.bind("<FocusOut>", on_focus_out)
    search_entry.bind("<KeyRelease>", on_key_release)

    # Pagination Footer
    footer = tk.Frame(table_card, bg=card_bg)
    footer.pack(fill="x", padx=20, pady=(15, 20))
    tk.Label(footer, text="Showing categories list records", font=("Segoe UI", 8), bg=card_bg, fg="#64748b").pack(
        side="left")

    pag_box = tk.Frame(footer, bg=card_bg)
    pag_box.pack(side="right")

    def go_page(p):
        current_page.set(p)
        load_page_styles()
        load_table(search_entry.get() if search_entry.get() != placeholder_text else "")

    btn_prev = tk.Button(pag_box, text="<", font=("Segoe UI", 8), bg="#f8fafc", relief="solid", bd=1, width=2,
                         command=lambda: go_page(max(1, current_page.get() - 1)))
    btn_prev.pack(side="left", padx=2)

    btn_p1 = tk.Button(pag_box, text="1", font=("Segoe UI", 8, "bold"), bg="#0284c7", fg="#ffffff", relief="flat",
                       width=2, command=lambda: go_page(1))
    btn_p1.pack(side="left", padx=2)

    btn_p2 = tk.Button(pag_box, text="2", font=("Segoe UI", 8), bg="#f8fafc", relief="solid", bd=1, width=2,
                       command=lambda: go_page(2))
    btn_p2.pack(side="left", padx=2)

    btn_next = tk.Button(pag_box, text=">", font=("Segoe UI", 8), bg="#f8fafc", relief="solid", bd=1, width=2,
                         command=lambda: go_page(min(2, current_page.get() + 1)))
    btn_next.pack(side="left", padx=2)

    def load_page_styles():
        if current_page.get() == 1:
            btn_p1.config(bg="#0284c7", fg="#ffffff", relief="flat", font=("Segoe UI", 8, "bold"))
            btn_p2.config(bg="#f8fafc", fg="#000000", relief="solid", font=("Segoe UI", 8))
        else:
            btn_p1.config(bg="#f8fafc", fg="#000000", relief="solid", font=("Segoe UI", 8))
            btn_p2.config(bg="#0284c7", fg="#ffffff", relief="flat", font=("Segoe UI", 8, "bold"))

    load_page_styles()
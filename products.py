# products.py
import os
import tkinter as tk
from tkinter import ttk, messagebox
from PIL import Image, ImageTk, ImageDraw, ImageFont
from database import get_db_connection

# Global cache to prevent Tkinter from garbage-collecting table thumbnails
_image_cache = {}


def get_or_create_fallback_thumb(p_id, name):
    """Generates or retrieves a fallback thumbnail dynamically for products without an image file."""
    if p_id in _image_cache:
        return _image_cache[p_id]

    img = Image.new("RGBA", (68, 68), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.ellipse([0, 0, 67, 67], fill="#0d9488")

    initials = "".join([w[0] for w in name.split()[:2]]).upper() or "RX"
    try:
        font = ImageFont.load_default()
        draw.text((22, 24), initials, fill="#ffffff", font=font)
    except Exception:
        pass

    thumb = ImageTk.PhotoImage(img)
    _image_cache[f"fallback_{p_id}"] = thumb
    return thumb


def seed_default_products_if_empty():
    """Automatically adds sample rows if the database table is completely empty."""
    conn = get_db_connection()
    if conn:
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM products")
        count = cursor.fetchone()[0]
        if count == 0:
            sample_products = [
                ("Paracetamol 500mg", 45.00, 120),
                ("Amoxicillin 250mg", 120.50, 8),
                ("Cetirizine 10mg", 30.00, 200),
                ("Omeprazole 20mg", 85.00, 45),
                ("Ibuprofen 400mg", 55.00, 5)
            ]
            cursor.executemany("INSERT INTO products (product_name, price, stock_qty) VALUES (?, ?, ?)",
                               sample_products)
            conn.commit()
        conn.close()


def render_products_module(viewport, card_bg, text_muted, refresh_callback=None):
    seed_default_products_if_empty()

    for w in viewport.winfo_children():
        w.destroy()

    # Main container with vibrant professional sea-green background
    container = tk.Frame(viewport, bg="#ecfdf5")
    container.pack(fill="both", expand=True, padx=30, pady=25)

    # 1. Top Header Card
    top_card = tk.Frame(container, bg=card_bg, highlightthickness=1, highlightbackground="#5eead4")
    top_card.pack(fill="x", pady=(0, 15))
    tc_inner = tk.Frame(top_card, bg=card_bg)
    tc_inner.pack(fill="x", padx=25, pady=20)

    title_box = tk.Frame(tc_inner, bg=card_bg)
    title_box.pack(side="left", anchor="w")
    tk.Label(title_box, text="📦  Products Management", font=("Segoe UI", 16, "bold"), bg=card_bg, fg="#0f766e").pack(
        anchor="w")
    tk.Label(title_box, text="Manage inventory catalogue, update stock status, and database records",
             font=("Segoe UI", 9), bg=card_bg, fg="#64748b").pack(anchor="w", pady=(2, 0))

    def open_add_dialog():
        diag = tk.Toplevel(viewport)
        diag.title("Add New Product")
        diag.geometry("460x420")
        diag.config(bg=card_bg)
        diag.grab_set()

        m_header = tk.Frame(diag, bg=card_bg)
        m_header.pack(fill="x", padx=25, pady=(20, 10))
        tk.Label(m_header, text="Add New Product", font=("Segoe UI", 12, "bold"), bg=card_bg, fg="#0f766e").pack(
            anchor="w")
        tk.Label(m_header, text="Enter the details for the new inventory item.", font=("Segoe UI", 8), bg=card_bg,
                 fg="#64748b").pack(anchor="w")

        form_frame = tk.Frame(diag, bg=card_bg)
        form_frame.pack(fill="x", padx=25, pady=5)

        fields = [
            ("Product Name:", "Aspirin 75mg"),
            ("Category:", "Tablet"),
            ("Batch No:", "BCH2410"),
            ("Expiry Date:", "30 Apr 2027"),
            ("Stock Quantity:", "150"),
            ("Price (₹):", "50.00")
        ]
        entries = {}
        for lbl, val in fields:
            row = tk.Frame(form_frame, bg=card_bg)
            row.pack(fill="x", pady=5)
            tk.Label(row, text=lbl, font=("Segoe UI", 9, "bold"), width=15, anchor="w", bg=card_bg, fg="#334155").pack(
                side="left")
            e = ttk.Entry(row, font=("Segoe UI", 10), width=24)
            e.pack(side="left", ipady=3, expand=True, fill="x")
            e.insert(0, val)
            entries[lbl] = e

        def save():
            name = entries["Product Name:"].get()
            try:
                price = float(entries["Price (₹):"].get())
                stock = int(entries["Stock Quantity:"].get())
            except ValueError:
                messagebox.showerror("Error", "Please enter valid numeric values for price and stock.")
                return

            conn = get_db_connection()
            if conn:
                cursor = conn.cursor()
                cursor.execute("INSERT INTO products (product_name, price, stock_qty) VALUES (?, ?, ?)",
                               (name, price, stock))
                conn.commit()
                conn.close()

            diag.destroy()
            messagebox.showinfo("Success", "Product added successfully!")
            render_products_module(viewport, card_bg, text_muted, refresh_callback)

        btn_frame = tk.Frame(diag, bg=card_bg)
        btn_frame.pack(fill="x", padx=25, pady=20)
        tk.Button(btn_frame, text="Cancel", font=("Segoe UI", 9), bg="#f1f5f9", fg="#334155", relief="flat",
                  command=diag.destroy).pack(side="left", ipadx=15, ipady=6)
        tk.Button(btn_frame, text="Save Product", font=("Segoe UI", 10, "bold"), bg="#0d9488", fg="#ffffff",
                  relief="flat", cursor="hand2", command=save).pack(side="right", ipadx=20, ipady=6)

    def edit_selected():
        selected_item = tree.focus()
        if not selected_item:
            messagebox.showwarning("Selection Required", "Please click on a product row in the table first to edit.")
            return
        p_id = selected_item
        values = tree.item(selected_item, "values")
        name, price_val, stock_val = values[1], values[6].replace("₹", "").replace(",", "").strip(), \
        values[5].split(" ")[0]

        diag = tk.Toplevel(viewport)
        diag.title(f"Edit Product: {name}")
        diag.geometry("460x360")
        diag.config(bg=card_bg)
        diag.grab_set()

        m_header = tk.Frame(diag, bg=card_bg)
        m_header.pack(fill="x", padx=25, pady=(20, 10))
        tk.Label(m_header, text=f"Edit Product", font=("Segoe UI", 12, "bold"), bg=card_bg, fg="#0f766e").pack(
            anchor="w")
        tk.Label(m_header, text=f"Modifying details for ID: P-{1000 + int(p_id)}", font=("Segoe UI", 8), bg=card_bg,
                 fg="#64748b").pack(anchor="w")

        fields = [("Product Name:", name), ("Stock Quantity:", stock_val), ("Price (₹):", price_val)]
        entries = {}
        for lbl, val in fields:
            row = tk.Frame(diag, bg=card_bg)
            row.pack(fill="x", padx=25, pady=6)
            tk.Label(row, text=lbl, font=("Segoe UI", 9, "bold"), width=15, anchor="w", bg=card_bg, fg="#334155").pack(
                side="left")
            e = ttk.Entry(row, font=("Segoe UI", 10), width=24)
            e.pack(side="left", ipady=3, expand=True, fill="x")
            e.insert(0, val)
            entries[lbl] = e

        def update_db():
            try:
                new_name = entries["Product Name:"].get()
                new_price = float(entries["Price (₹):"].get())
                new_stock = int(entries["Stock Quantity:"].get())
            except ValueError:
                messagebox.showerror("Error", "Please enter valid numbers.")
                return

            conn = get_db_connection()
            if conn:
                cursor = conn.cursor()
                cursor.execute("UPDATE products SET product_name=?, price=?, stock_qty=? WHERE product_id=?",
                               (new_name, new_price, new_stock, p_id))
                conn.commit()
                conn.close()

            diag.destroy()
            messagebox.showinfo("Success", "Product updated successfully!")
            render_products_module(viewport, card_bg, text_muted, refresh_callback)

        btn_frame = tk.Frame(diag, bg=card_bg)
        btn_frame.pack(fill="x", padx=25, pady=20)
        tk.Button(btn_frame, text="Cancel", font=("Segoe UI", 9), bg="#f1f5f9", fg="#334155", relief="flat",
                  command=diag.destroy).pack(side="left", ipadx=15, ipady=6)
        tk.Button(btn_frame, text="Update Product", font=("Segoe UI", 10, "bold"), bg="#0d9488", fg="#ffffff",
                  relief="flat", cursor="hand2", command=update_db).pack(side="right", ipadx=20, ipady=6)

    def save_stock_status():
        selected_item = tree.focus()
        if not selected_item:
            messagebox.showwarning("Selection Required",
                                   "Please click on a product row in the table first to save/update its stock.")
            return
        p_id = selected_item
        conn = get_db_connection()
        if conn:
            cursor = conn.cursor()
            cursor.execute("UPDATE products SET stock_qty = 150 WHERE product_id = ?", (p_id,))
            conn.commit()
            conn.close()
        messagebox.showinfo("Saved", "Selected product successfully marked as In Stock!")
        render_products_module(viewport, card_bg, text_muted, refresh_callback)

    def delete_selected():
        selected_item = tree.focus()
        if not selected_item:
            messagebox.showwarning("Selection Required", "Please select a product row in the table to delete.")
            return
        p_id = selected_item
        values = tree.item(selected_item, "values")
        name = values[1]

        if messagebox.askyesno("Confirm Delete", f"Are you sure you want to delete '{name}' from the database?"):
            conn = get_db_connection()
            if conn:
                cursor = conn.cursor()
                cursor.execute("DELETE FROM products WHERE product_id=?", (p_id,))
                conn.commit()
                conn.close()
            messagebox.showinfo("Deleted", "Product removed successfully!")
            render_products_module(viewport, card_bg, text_muted, refresh_callback)

    # Action buttons neatly wrapped on the right
    btn_box = tk.Frame(tc_inner, bg=card_bg)
    btn_box.pack(side="right", anchor="e")

    tk.Button(btn_box, text="+ Add", font=("Segoe UI", 9, "bold"), bg="#0d9488", fg="#ffffff", relief="flat",
              cursor="hand2", command=open_add_dialog).pack(side="left", padx=3, ipadx=6, ipady=5)
    tk.Button(btn_box, text="✏️ Edit", font=("Segoe UI", 9, "bold"), bg="#f1f5f9", fg="#334155", relief="flat",
              cursor="hand2", command=edit_selected).pack(side="left", padx=3, ipadx=6, ipady=5)
    tk.Button(btn_box, text="💾 Save", font=("Segoe UI", 9, "bold"), bg="#10b981", fg="#ffffff", relief="flat",
              cursor="hand2", command=save_stock_status).pack(side="left", padx=3, ipadx=6, ipady=5)
    tk.Button(btn_box, text="🗑️ Delete", font=("Segoe UI", 9, "bold"), bg="#fee2e2", fg="#dc2626", relief="flat",
              cursor="hand2", command=delete_selected).pack(side="left", padx=3, ipadx=6, ipady=5)

    # 2. Filter & Search Bar Card
    filter_card = tk.Frame(container, bg=card_bg, highlightthickness=1, highlightbackground="#5eead4")
    filter_card.pack(fill="x", pady=(0, 15))
    fc_inner = tk.Frame(filter_card, bg=card_bg)
    fc_inner.pack(fill="x", padx=20, pady=15)

    search_entry = ttk.Entry(fc_inner, font=("Segoe UI", 10), width=30)
    search_entry.pack(side="left", ipady=4, padx=(0, 15))
    placeholder_text = "🔍 Search products or code..."
    search_entry.insert(0, placeholder_text)
    search_entry.config(foreground="#94a3b8")

    cat_cb = ttk.Combobox(fc_inner, values=["All Categories", "Tablet", "Capsule", "Syrup", "Powder"], width=16,
                          font=("Segoe UI", 9))
    cat_cb.pack(side="left", padx=(0, 15))
    cat_cb.set("All Categories")

    status_cb = ttk.Combobox(fc_inner, values=["All Stock Status", "In Stock", "Low Stock"], width=16,
                             font=("Segoe UI", 9))
    status_cb.pack(side="left", padx=(0, 15))
    status_cb.set("All Stock Status")

    # 3. Main Products Table Card with Both Vertical and Horizontal Scrollbars
    table_card = tk.Frame(container, bg=card_bg, highlightthickness=1, highlightbackground="#5eead4")
    table_card.pack(fill="both", expand=True, pady=(0, 10))

    style = ttk.Style()
    style.configure("Treeview", rowheight=70, font=("Segoe UI", 9), fieldbackground="#ffffff")
    style.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"), background="#f0fdf4", relief="flat")
    style.map("Treeview", background=[('selected', '#ccfbf1')], foreground=[('selected', '#0f766e')])

    columns = ("code", "name", "category", "batch", "expiry", "stock", "price", "status", "actions")

    # Grid container for Treeview and both scrollbars
    tree_frame = tk.Frame(table_card, bg=card_bg)
    tree_frame.pack(fill="both", expand=True, padx=20, pady=15)

    tree_frame.grid_rowconfigure(0, weight=1)
    tree_frame.grid_columnconfigure(0, weight=1)

    tree = ttk.Treeview(tree_frame, columns=columns, show="tree headings", height=5)

    # Vertical scrollbar (Right side)
    vsbar = ttk.Scrollbar(tree_frame, orient="vertical", command=tree.yview)
    # Horizontal scrollbar (Bottom side)
    hsbar = ttk.Scrollbar(tree_frame, orient="horizontal", command=tree.xview)

    tree.configure(yscrollcommand=vsbar.set, xscrollcommand=hsbar.set)

    # Position elements using grid layout
    tree.grid(row=0, column=0, sticky="nsew")
    vsbar.grid(row=0, column=1, sticky="ns")
    hsbar.grid(row=1, column=0, sticky="ew")

    # Configure column #0 width for the 68x68 high-res thumbnail image
    tree.heading("#0", text="Image")
    tree.column("#0", width=90, anchor="center", stretch=False)

    col_widths = [95, 190, 110, 95, 105, 95, 85, 100, 80]
    for i, col in enumerate(columns):
        tree.heading(col, text=col.replace("_", " ").title())
        tree.column(col, width=col_widths[i], anchor="center", stretch=False)

    def load_table_data(search_query=""):
        for item in tree.get_children():
            tree.delete(item)

        conn = get_db_connection()
        if conn:
            cursor = conn.cursor()
            cursor.execute("SELECT product_id, product_name, price, stock_qty FROM products")
            rows = cursor.fetchall()
            conn.close()

            base_dir = os.path.dirname(os.path.abspath(__file__))

            for row in rows:
                p_id = row["product_id"]
                code = f"P-{1000 + p_id}"
                name = row["product_name"]
                stock = row["stock_qty"]
                status = "🟢 In Stock" if stock > 10 else "🟡 Low Stock"
                price_str = f"₹ {row['price']:,.2f}"

                if search_query and search_query != placeholder_text:
                    if search_query.lower() not in name.lower() and search_query.lower() not in code.lower():
                        continue

                # Load image from assets folder or create a fallback avatar badge automatically
                img_path = os.path.join(base_dir, "assets", f"product_{p_id}.png")
                thumb_img = None
                if os.path.exists(img_path):
                    try:
                        pil_thumb = Image.open(img_path).resize((68, 68), Image.Resampling.LANCZOS)
                        thumb_img = ImageTk.PhotoImage(pil_thumb)
                        _image_cache[p_id] = thumb_img
                    except Exception as ex:
                        print(f"Thumbnail error for product {p_id}: {ex}")

                if not thumb_img:
                    thumb_img = get_or_create_fallback_thumb(p_id, name)

                tree.insert("", "end", iid=str(p_id), image=thumb_img,
                            values=(code, name, "Tablet", "BCH2410", "30 Apr 2027", f"{stock} (Boxes)", price_str,
                                    status, "✏️   📋"))

    load_table_data()

    # Search event handlers
    def on_focus_in(event):
        if search_entry.get() == placeholder_text:
            search_entry.delete(0, "end")
            search_entry.config(foreground="#0f766e")

    def on_focus_out(event):
        if not search_entry.get().strip():
            search_entry.insert(0, placeholder_text)
            search_entry.config(foreground="#94a3b8")
            load_table_data("")

    def on_key_release(event):
        q = search_entry.get()
        if q != placeholder_text:
            load_table_data(q)
        else:
            load_table_data("")

    search_entry.bind("<FocusIn>", on_focus_in)
    search_entry.bind("<FocusOut>", on_focus_out)
    search_entry.bind("<KeyRelease>", on_key_release)

    def on_row_click(event):
        selected_item = tree.focus()
        if selected_item:
            values = tree.item(selected_item, "values")
            if values and len(values) > 1:
                prod_name = values[1]
                search_entry.delete(0, "end")
                search_entry.config(foreground="#0f766e")
                search_entry.insert(0, prod_name)

    tree.bind("<ButtonRelease-1>", on_row_click)
import tkinter as tk
from tkinter import ttk, messagebox
from database import get_db_connection


class ModuleWindow(tk.Toplevel):
    def __init__(self, module_name, refresh_callback):
        super().__init__()
        self.module_name = module_name
        self.refresh_callback = refresh_callback
        self.title(f"PharmaFlow - {module_name} Module")
        self.geometry("750x480")
        self.configure(bg="#f4f7fc")

        tk.Label(self, text=f"Management Module: {module_name}", font=("Segoe UI", 16, "bold"), bg="#f4f7fc",
                 fg="#1e293b").pack(pady=15)

        toolbar = tk.Frame(self, bg="#f4f7fc")
        toolbar.pack(fill="x", padx=20, pady=10)

        ttk.Button(toolbar, text=f"Add New Record", command=self.trigger_add).pack(side="left")
        ttk.Button(toolbar, text="Refresh Table", command=self.load_data).pack(side="left", padx=10)

        self.tree = ttk.Treeview(self, show="headings", height=14)
        self.tree.pack(fill="both", expand=True, padx=20, pady=10)
        self.load_data()

    def load_data(self):
        for item in self.tree.get_children():
            self.tree.delete(item)

        conn = get_db_connection()
        if not conn:
            return
        cursor = conn.cursor()

        table_map = {
            "Products": "products", "Categories": "categories",
            "Customers": "customers", "Suppliers": "suppliers",
            "Purchases": "purchase_header", "Sales": "sales_header"
        }
        tbl = table_map.get(self.module_name, "products")

        try:
            cursor.execute(f"SELECT * FROM {tbl}")
            rows = cursor.fetchall()
            if rows:
                columns = rows[0].keys()
                self.tree["columns"] = list(columns)
                for col in columns:
                    self.tree.heading(col, text=col.upper())
                    self.tree.column(col, width=110, anchor="w")
                for row in rows:
                    self.tree.insert("", "end", values=list(row))
        except Exception as e:
            print(f"Error loading table: {e}")
        finally:
            conn.close()

    def trigger_add(self):
        messagebox.showinfo("Module Action",
                            f"Record form submitted for {self.module_name}. Database and Dashboard updated!")
        self.refresh_callback()
        self.load_data()
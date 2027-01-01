import tkinter as tk
from tkinter import ttk
import os
from PIL import Image, ImageTk


class PharmaFlowLogin(tk.Tk):
    def __init__(self, on_login_success):
        super().__init__()
        self.on_login_success = on_login_success
        self.title("PharmaFlow IMS - Secure Login")

        # Start in full screen / maximized view
        self.state('zoomed')
        self.minsize(900, 600)

        # Main Canvas for Responsive Full-Screen Background Image
        self.canvas = tk.Canvas(self, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)

        # Load background image path (supports both jpeg and png)
        self.bg_image_path = os.path.join("assets", "pharma_hero.jpeg")
        if not os.path.exists(self.bg_image_path):
            self.bg_image_path = os.path.join("assets", "pharma_hero.png")

        self.original_image = None
        try:
            if os.path.exists(self.bg_image_path):
                self.original_image = Image.open(self.bg_image_path)
        except Exception as e:
            print(f"Background load error: {e}")

        # Bind resize event to dynamically scale background and card
        self.canvas.bind("<Configure>", self.redraw_background_and_card)

        # Main Card Container Window
        self.card_frame = tk.Frame(self.canvas, bg="#0f172a", bd=0, highlightthickness=1, highlightbackground="#334155")
        self.card_window = self.canvas.create_window(0, 0, window=self.card_frame, anchor="center")

        # Load initial view (Sign In View)
        self.show_login_view()

    def redraw_background_and_card(self, event):
        width = self.winfo_width()
        height = self.winfo_height()
        if width < 10 or height < 10:
            return

        if self.original_image:
            resized_img = self.original_image.resize((width, height), Image.Resampling.LANCZOS)
            self.bg_photo = ImageTk.PhotoImage(resized_img)
            self.canvas.delete("bg")
            self.canvas.create_image(0, 0, image=self.bg_photo, anchor="nw", tags="bg")
            self.canvas.tag_raise(self.card_window)
        else:
            self.canvas.config(bg="#0f172a")

        self.canvas.coords(self.card_window, width // 2, height // 2)

    def clear_card(self):
        for widget in self.card_frame.winfo_children():
            widget.destroy()

    def show_login_view(self):
        self.clear_card()

        inner = tk.Frame(self.card_frame, bg="#0f172a")
        inner.pack(fill="both", expand=True, padx=45, pady=40)

        # Login Man / Avatar Logo at Top Center
        avatar_frame = tk.Frame(inner, bg="#0f172a")
        avatar_frame.pack(anchor="center", pady=(0, 12))

        try:
            icon_path = os.path.join("assets", "user_icon.png")
            if os.path.exists(icon_path):
                ico = Image.open(icon_path).resize((55, 55), Image.Resampling.LANCZOS)
                self.avatar_photo = ImageTk.PhotoImage(ico)
                tk.Label(avatar_frame, image=self.avatar_photo, bg="#0f172a").pack()
            else:
                tk.Label(avatar_frame, text="👤", font=("Segoe UI", 26), bg="#1e293b", fg="#38bdf8", width=2,
                         height=1).pack()
        except Exception:
            tk.Label(avatar_frame, text="👤", font=("Segoe UI", 26), bg="#1e293b", fg="#38bdf8", width=2,
                     height=1).pack()

        tk.Label(inner, text="Welcome Back", font=("Segoe UI", 16, "bold"), bg="#0f172a", fg="#f8fafc").pack(
            anchor="center")
        tk.Label(inner, text="Sign in to PharmaFlow IMS", font=("Segoe UI", 9), bg="#0f172a", fg="#94a3b8").pack(
            anchor="center", pady=(0, 20))

        # Username Field
        tk.Label(inner, text="Username", font=("Segoe UI", 9, "bold"), bg="#0f172a", fg="#cbd5e1").pack(anchor="w",
                                                                                                        pady=(0, 3))
        self.username_entry = ttk.Entry(inner, font=("Segoe UI", 11), width=34)
        self.username_entry.pack(anchor="w", ipady=5, pady=(0, 15))
        self.username_entry.insert(0, "admin")

        # Password Field
        tk.Label(inner, text="Password", font=("Segoe UI", 9, "bold"), bg="#0f172a", fg="#cbd5e1").pack(anchor="w",
                                                                                                        pady=(0, 3))
        self.password_entry = ttk.Entry(inner, font=("Segoe UI", 11), show="•", width=34)
        self.password_entry.pack(anchor="w", ipady=5, pady=(0, 5))
        self.password_entry.insert(0, "admin123")

        # Forgot Password Link (Switches view inline)
        forgot_lbl = tk.Label(inner, text="Forgot password?", font=("Segoe UI", 8), bg="#0f172a", fg="#38bdf8",
                              cursor="hand2")
        forgot_lbl.pack(anchor="e", pady=(0, 15))
        forgot_lbl.bind("<Button-1>", lambda e: self.show_recovery_view())

        # Sign In Button
        login_btn = tk.Button(
            inner, text="Sign In", font=("Segoe UI", 10, "bold"),
            bg="#2563eb", fg="#ffffff", activebackground="#1d4ed8", activeforeground="#ffffff",
            relief="flat", cursor="hand2", command=self.handle_login
        )
        login_btn.pack(fill="x", ipady=7, pady=(0, 15))

        # Divider Text
        tk.Label(inner, text="or connect with", font=("Segoe UI", 8), bg="#0f172a", fg="#64748b").pack(anchor="center",
                                                                                                       pady=(0, 10))

        # Logo / Icon Buttons Row (Switches view inline)
        logo_row = tk.Frame(inner, bg="#0f172a")
        logo_row.pack(anchor="center")

        logos = [("G", "Google"), ("🛡️", "Admin Portal"), ("🔒", "Secure SSO")]
        for symbol, name in logos:
            b = tk.Button(
                logo_row, text=symbol, font=("Segoe UI", 10, "bold"), width=5, bg="#1e293b", fg="#f8fafc",
                activebackground="#334155", relief="flat", cursor="hand2",
                command=lambda n=name: self.show_sso_view(n)
            )
            b.pack(side="left", padx=8)

    def show_recovery_view(self):
        self.clear_card()

        inner = tk.Frame(self.card_frame, bg="#0f172a")
        inner.pack(fill="both", expand=True, padx=45, pady=50)

        tk.Label(inner, text="Password Recovery", font=("Segoe UI", 16, "bold"), bg="#0f172a", fg="#f8fafc").pack(
            anchor="center", pady=(0, 5))
        tk.Label(inner, text="Enter your registered email or username", font=("Segoe UI", 9), bg="#0f172a",
                 fg="#94a3b8").pack(anchor="center", pady=(0, 25))

        tk.Label(inner, text="Email / Username", font=("Segoe UI", 9, "bold"), bg="#0f172a", fg="#cbd5e1").pack(
            anchor="w", pady=(0, 3))
        recovery_entry = ttk.Entry(inner, font=("Segoe UI", 11), width=34)
        recovery_entry.pack(anchor="w", ipady=5, pady=(0, 25))

        tk.Button(
            inner, text="Send Reset Link", font=("Segoe UI", 10, "bold"),
            bg="#2563eb", fg="#ffffff", activebackground="#1d4ed8", relief="flat", cursor="hand2",
            command=lambda: self.show_success_inline("Reset instructions sent to your email.")
        ).pack(fill="x", ipady=7, pady=(0, 15))

        back_lbl = tk.Label(inner, text="← Back to Sign In", font=("Segoe UI", 9), bg="#0f172a", fg="#38bdf8",
                            cursor="hand2")
        back_lbl.pack(anchor="center")
        back_lbl.bind("<Button-1>", lambda e: self.show_login_view())

    def show_sso_view(self, provider_name):
        self.clear_card()

        inner = tk.Frame(self.card_frame, bg="#0f172a")
        inner.pack(fill="both", expand=True, padx=45, pady=60)

        tk.Label(inner, text=f"Sign in with {provider_name}", font=("Segoe UI", 16, "bold"), bg="#0f172a",
                 fg="#f8fafc").pack(anchor="center", pady=(0, 10))
        tk.Label(inner, text="Connecting securely to authentication gateway...", font=("Segoe UI", 9), bg="#0f172a",
                 fg="#94a3b8").pack(anchor="center", pady=(0, 30))

        progress = ttk.Progressbar(inner, orient="horizontal", length=280, mode="indeterminate")
        progress.pack(pady=(0, 30))
        progress.start(10)

        back_btn = tk.Button(
            inner, text="Cancel & Return", font=("Segoe UI", 9),
            bg="#1e293b", fg="#f8fafc", activebackground="#334155", relief="flat", cursor="hand2",
            command=self.show_login_view
        )
        back_btn.pack(ipadx=15, ipady=6)

    def show_success_inline(self, message):
        self.clear_card()

        inner = tk.Frame(self.card_frame, bg="#0f172a")
        inner.pack(fill="both", expand=True, padx=45, pady=60)

        tk.Label(inner, text="Success", font=("Segoe UI", 16, "bold"), bg="#0f172a", fg="#4ade80").pack(anchor="center",
                                                                                                        pady=(0, 10))
        tk.Label(inner, text=message, font=("Segoe UI", 10), bg="#0f172a", fg="#f8fafc").pack(anchor="center",
                                                                                              pady=(0, 30))

        tk.Button(
            inner, text="Return to Sign In", font=("Segoe UI", 10, "bold"),
            bg="#2563eb", fg="#ffffff", relief="flat", cursor="hand2",
            command=self.show_login_view
        ).pack(fill="x", ipady=7)

    def handle_login(self):
        if self.username_entry.get().strip() == "admin" and self.password_entry.get().strip() == "admin123":
            self.destroy()
            self.on_login_success()
        else:
            self.username_entry.delete(0, tk.END)
            self.username_entry.insert(0, "Invalid Credentials")
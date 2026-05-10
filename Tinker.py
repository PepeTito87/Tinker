import tkinter as tk
from tkinter import messagebox, ttk
import sqlite3
import csv
import matplotlib.pyplot as plt
import hashlib
import datetime
import shutil

print("Script starting...")

def init_db():
    print("Setting up database...")
    try:
        with sqlite3.connect("inventory.db") as conn:
            c = conn.cursor()
            c.execute('''CREATE TABLE IF NOT EXISTS items 
                         (item_id TEXT PRIMARY KEY, name TEXT, location TEXT, units INTEGER, 
                          min_units INTEGER, max_units INTEGER, price REAL, last_modified_by TEXT)''')
            c.execute('''CREATE TABLE IF NOT EXISTS comments 
                         (comment_id INTEGER PRIMARY KEY AUTOINCREMENT, item_id TEXT, comment TEXT, 
                          FOREIGN KEY(item_id) REFERENCES items(item_id))''')
            c.execute('''CREATE TABLE IF NOT EXISTS request_orders 
                         (ro_id INTEGER PRIMARY KEY AUTOINCREMENT, item_id TEXT, name TEXT, units INTEGER, status TEXT, 
                          FOREIGN KEY(item_id) REFERENCES items(item_id))''')
            c.execute('''CREATE TABLE IF NOT EXISTS users 
                         (username TEXT PRIMARY KEY, password_hash TEXT)''')
            c.execute('''CREATE TABLE IF NOT EXISTS moves 
                         (move_id INTEGER PRIMARY KEY AUTOINCREMENT, item_id TEXT, username TEXT, 
                          action TEXT, units INTEGER, old_location TEXT, new_location TEXT, timestamp TEXT)''')
            conn.commit()
    except sqlite3.Error as e:
        print(f"Database setup failed: {e}")
        raise

class InventoryApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Inventory Tracker WITH QR - Login")
        self.root.geometry("400x300")
        self.current_user = None
        self.SOLD_LOCATION = "SOLD"
        self.WH_LOCATION = "WH"
        self.VARIANCE_LOCATION = "VARIANCE"
        self.DAMAGED_LOCATION = "DAMAGED"
        self.RECEIVING_LOCATION = "RCV"
        self.RECYCLE_BIN_LOCATION = "RECYCLE_BIN"
        init_db()
        self.show_login_screen()
        self.start_backup_schedule()  # Start the backup schedule

    def hash_password(self, password):
        return hashlib.sha256(password.encode()).hexdigest()

    def backup_database(self):
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_file = f"inventory_backup_{timestamp}.db"
        try:
            shutil.copy2("inventory.db", backup_file)
            print(f"Database backed up to {backup_file}")
        except IOError as e:
            print(f"Backup failed: {e}")

    def start_backup_schedule(self):
        self.backup_database()
        self.root.after(3600000, self.start_backup_schedule)  # Backup every hour (3600000 ms)

    def logout(self):
        print(f"Logging out user: {self.current_user}")
        self.current_user = None
        for widget in self.root.winfo_children():
            widget.destroy()
        self.show_login_screen()
        self.root.title("Inventory Tracker WITH QR - Login")
        self.root.geometry("400x300")

    def show_login_screen(self):
        self.login_frame = ttk.Frame(self.root)
        self.login_frame.place(relx=0.5, rely=0.5, anchor="center")

        ttk.Label(self.login_frame, text="Login", font=("Arial", 14, "bold")).pack(pady=10)
        ttk.Label(self.login_frame, text="Username:").pack(pady=5)
        self.username_entry = ttk.Entry(self.login_frame)
        self.username_entry.pack(pady=5)
        ttk.Label(self.login_frame, text="Password:").pack(pady=5)
        self.password_entry = ttk.Entry(self.login_frame, show="*")
        self.password_entry.pack(pady=5)

        ttk.Button(self.login_frame, text="Login", command=self.attempt_login).pack(pady=10)
        ttk.Button(self.login_frame, text="Create User", command=self.show_create_user).pack(pady=5)

    def attempt_login(self):
        username = self.username_entry.get().strip()
        password = self.password_entry.get().strip()
        password_hash = self.hash_password(password)

        try:
            with sqlite3.connect("inventory.db") as conn:
                c = conn.cursor()
                c.execute("SELECT password_hash FROM users WHERE username = ?", (username,))
                result = c.fetchone()
                if result and result[0] == password_hash:
                    self.current_user = username
                    self.login_frame.destroy()
                    self.build_main_gui()
                else:
                    messagebox.showerror("Error", "Invalid username or password")
                    self.password_entry.delete(0, tk.END)
        except sqlite3.Error as e:
            messagebox.showerror("Error", f"Database error: {e}")

    def show_create_user(self):
        create_dialog = ttk.Frame(self.root)
        create_dialog.place(relx=0.5, rely=0.5, anchor="center")
        ttk.Label(create_dialog, text="Create New User", font=("Arial", 12, "bold")).pack(pady=5)
        ttk.Label(create_dialog, text="Username:").pack(pady=5)
        new_username_entry = ttk.Entry(create_dialog)
        new_username_entry.pack(pady=5)
        ttk.Label(create_dialog, text="Password:").pack(pady=5)
        new_password_entry = ttk.Entry(create_dialog, show="*")
        new_password_entry.pack(pady=5)

        def save_new_user():
            username = new_username_entry.get().strip()
            password = new_password_entry.get().strip()
            if not (username and password):
                messagebox.showerror("Error", "Username and password are required")
                return
            password_hash = self.hash_password(password)
            try:
                with sqlite3.connect("inventory.db") as conn:
                    c = conn.cursor()
                    c.execute("INSERT INTO users (username, password_hash) VALUES (?, ?)", (username, password_hash))
                    conn.commit()
                messagebox.showinfo("Success", f"User '{username}' created successfully")
                create_dialog.destroy()
            except sqlite3.IntegrityError:
                messagebox.showerror("Error", "Username already exists")
            except sqlite3.Error as e:
                messagebox.showerror("Error", f"Database error: {e}")

        ttk.Button(create_dialog, text="Save", command=save_new_user).pack(pady=5)
        ttk.Button(create_dialog, text="Cancel", command=create_dialog.destroy).pack(pady=5)

    def build_main_gui(self):
        print(f"Building GUI for user: {self.current_user}")
        self.root.title(f"Inventory Tracker WITH QR - {self.current_user}")
        self.root.geometry("600x500")
        self.items = {}
        self.scanned_barcode = None

        style = ttk.Style()
        style.configure("TButton", padding=5)
        style.configure("TLabel", font=("Arial", 10))

        ttk.Label(self.root, text=f"Inventory Tracker (Logged in as: {self.current_user})", font=("Arial", 14, "bold")).grid(row=0, column=0, columnspan=3, pady=10)
        
        self.barcode_label = ttk.Label(self.root, text="Scanned Barcode/QR: None", font=("Arial", 10))
        self.barcode_label.grid(row=1, column=0, columnspan=2, pady=5)

        ttk.Label(self.root, text="Name or Scan Barcode/QR:").grid(row=2, column=0, padx=5, pady=5, sticky="e")
        self.name_entry = ttk.Entry(self.root)
        self.name_entry.grid(row=2, column=1, padx=5, pady=5)
        self.name_entry.bind("<Return>", self.handle_scan_add)

        ttk.Label(self.root, text="Location:").grid(row=3, column=0, padx=5, pady=5, sticky="e")
        self.loc_entry = ttk.Entry(self.root)
        self.loc_entry.grid(row=3, column=1, padx=5, pady=5)
        
        ttk.Label(self.root, text="Units:").grid(row=4, column=0, padx=5, pady=5, sticky="e")
        self.units_entry = ttk.Entry(self.root)
        self.units_entry.grid(row=4, column=1, padx=5, pady=5)
        
        ttk.Label(self.root, text="Price ($):").grid(row=5, column=0, padx=5, pady=5, sticky="e")
        self.price_entry = ttk.Entry(self.root)
        self.price_entry.grid(row=5, column=1, padx=5, pady=5)
        
        ttk.Button(self.root, text="Add Item", command=self.add_item).grid(row=6, column=0, columnspan=2, pady=10)

        ttk.Label(self.root, text="Move/Search Name or Scan Barcode/QR:").grid(row=7, column=0, padx=5, pady=5, sticky="e")
        self.move_name_entry = ttk.Entry(self.root)
        self.move_name_entry.grid(row=7, column=1, padx=5, pady=5)
        self.move_name_entry.bind("<Return>", self.handle_scan_move)

        ttk.Label(self.root, text="Units to Move:").grid(row=8, column=0, padx=5, pady=5, sticky="e")
        self.move_units_entry = ttk.Entry(self.root)
        self.move_units_entry.grid(row=8, column=1, padx=5, pady=5)

        ttk.Label(self.root, text="New Location:").grid(row=9, column=0, padx=5, pady=5, sticky="e")
        self.new_loc_entry = ttk.Entry(self.root)
        self.new_loc_entry.grid(row=9, column=1, padx=5, pady=5)

        ttk.Button(self.root, text="Move Units", command=self.move_units).grid(row=10, column=0, pady=5)
        ttk.Button(self.root, text="Delete Item", command=self.delete_item).grid(row=10, column=1, pady=5)

        ttk.Button(self.root, text="View Totals", command=self.view_totals).grid(row=13, column=0, pady=5, padx=5)
        ttk.Button(self.root, text="Export to CSV", command=self.export_to_csv).grid(row=13, column=1, pady=5, padx=5)
        ttk.Button(self.root, text="View Low Inventory Pie", command=self.view_low_inventory_pie).grid(row=13, column=2, pady=5, padx=5)
        ttk.Button(self.root, text="Modify Min/Max", command=self.modify_min_max).grid(row=14, column=0, pady=5, padx=5)
        ttk.Button(self.root, text="View Request Orders", command=self.view_request_orders).grid(row=14, column=1, pady=5, padx=5)
        ttk.Button(self.root, text="View Variance", command=self.view_variance).grid(row=14, column=2, pady=5, padx=5)
        ttk.Button(self.root, text="Add Bulk Units", command=self.add_bulk_units).grid(row=15, column=0, pady=5, padx=5)
        ttk.Button(self.root, text="View Move Log", command=self.view_move_log).grid(row=15, column=1, pady=5, padx=5)
        ttk.Button(self.root, text="View Recycle Bin", command=self.view_recycle_bin).grid(row=15, column=2, pady=5, padx=5)
        ttk.Button(self.root, text="View Sold by Location", command=self.view_sold_by_location).grid(row=16, column=0, pady=5, padx=5)
        ttk.Button(self.root, text="Logout", command=self.logout).grid(row=16, column=1, pady=5, padx=5)

        self.inventory_frame = ttk.Frame(self.root)
        self.inventory_frame.grid(row=17, column=0, columnspan=3, padx=10, pady=10, sticky="nsew")
        self.inventory_list = tk.Listbox(self.inventory_frame, height=15, width=70, selectmode=tk.SINGLE)
        self.inventory_list.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar = ttk.Scrollbar(self.inventory_frame, orient=tk.VERTICAL, command=self.inventory_list.yview)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.inventory_list.config(yscrollcommand=scrollbar.set)
        self.inventory_list.bind("<Double-1>", self.show_comments_dialog)

        self.load_items()
        self.update_display()
        print("GUI ready")

    def load_items(self):
        print("Loading items...")
        self.items = {}
        try:
            with sqlite3.connect("inventory.db") as conn:
                c = conn.cursor()
                c.execute("SELECT item_id, name, location, units, min_units, max_units, price, last_modified_by FROM items")
                for row in c.fetchall():
                    self.items[row[0]] = {
                        "name": row[1], "location": row[2], "units": row[3],
                        "min_units": row[4] if row[4] is not None else 0,
                        "max_units": row[5] if row[5] is not None else 0,
                        "price": row[6] if row[6] is not None else 0.0,
                        "last_modified_by": row[7] if row[7] is not None else "Unknown"
                    }
        except sqlite3.Error as e:
            print(f"Failed to load items: {e}")
            messagebox.showerror("Error", f"Database error: {e}")

    def log_move(self, item_id, action, units, old_location=None, new_location=None):
        timestamp = datetime.datetime.now().isoformat()
        try:
            with sqlite3.connect("inventory.db") as conn:
                c = conn.cursor()
                c.execute("INSERT INTO moves (item_id, username, action, units, old_location, new_location, timestamp) VALUES (?, ?, ?, ?, ?, ?, ?)",
                          (item_id, self.current_user, action, units, old_location, new_location, timestamp))
                conn.commit()
        except sqlite3.Error as e:
            print(f"Failed to log move: {e}")

    def verify_password(self, callback, dialog=None):
        try:
            with sqlite3.connect("inventory.db") as conn:
                c = conn.cursor()
                c.execute("SELECT password_hash FROM users WHERE username = ?", (self.current_user,))
                user_hash = c.fetchone()[0]
        except sqlite3.Error as e:
            messagebox.showerror("Error", f"Database error: {e}")
            return

        pwd_dialog = ttk.Frame(self.root)
        pwd_dialog.place(relx=0.5, rely=0.5, anchor="center")
        ttk.Label(pwd_dialog, text="Enter Your Password:").pack(pady=5)
        pwd_entry = ttk.Entry(pwd_dialog, show="*")
        pwd_entry.pack(pady=5)
        pwd_entry.focus_set()

        def check_password():
            if self.hash_password(pwd_entry.get()) == user_hash:
                pwd_dialog.destroy()
                callback()
            else:
                messagebox.showerror("Error", "Incorrect password")
                pwd_entry.delete(0, tk.END)

        ttk.Button(pwd_dialog, text="Submit", command=check_password).pack(pady=5)
        if dialog:
            ttk.Button(pwd_dialog, text="Cancel", command=lambda: [pwd_dialog.destroy(), dialog.destroy()]).pack(pady=5)
        else:
            ttk.Button(pwd_dialog, text="Cancel", command=pwd_dialog.destroy).pack(pady=5)

    def add_item(self):
        print("Adding item...")
        name = self.name_entry.get().strip()
        location = self.loc_entry.get().strip().upper()
        units = self.units_entry.get().strip()
        price = self.price_entry.get().strip()
        if not (name and location and units and price):
            messagebox.showerror("Error", "Name, Location, Units, and Price are required")
            return
        
        try:
            units = int(units)
            price = float(price)
            if units < 0:
                raise ValueError("Units cannot be negative")
            if price < 0:
                raise ValueError("Price cannot be negative")
            if location != self.RECEIVING_LOCATION and units > 1:
                raise ValueError("Only single units (1) can be added outside RCV. Use 'Add Bulk Units' for RCV.")
            item_id = f"{name}_{location}"

            if item_id in self.items:
                if location != self.RECEIVING_LOCATION:
                    self.items[item_id]["units"] += 1
                else:
                    self.items[item_id]["units"] += units
                self.items[item_id]["last_modified_by"] = self.current_user
                print(f"Added {units} units to existing {item_id}, total: {self.items[item_id]['units']}")
                with sqlite3.connect("inventory.db") as conn:
                    c = conn.cursor()
                    c.execute("UPDATE items SET units = ?, last_modified_by = ? WHERE item_id = ?",
                              (self.items[item_id]["units"], self.current_user, item_id))
                    conn.commit()
                self.log_move(item_id, "Add Units", units, location, location)
                self.update_display(highlight_item=item_id, action="add")
            else:
                def show_min_max_dialog():
                    dialog = ttk.Frame(self.root)
                    dialog.place(relx=0.5, rely=0.5, anchor="center")
                    ttk.Label(dialog, text=f"Set Min/Max for '{name}' at '{location}'").pack(pady=5)

                    ttk.Label(dialog, text="Min Units:").pack(pady=5)
                    min_entry = ttk.Entry(dialog)
                    min_entry.pack(pady=5)

                    ttk.Label(dialog, text="Max Units:").pack(pady=5)
                    max_entry = ttk.Entry(dialog)
                    max_entry.pack(pady=5)

                    def save_new_item():
                        try:
                            min_units = min_entry.get().strip()
                            max_units = max_entry.get().strip()
                            if not (min_units and max_units):
                                raise ValueError("Min and Max units are required for new locations")
                            min_units = int(min_units)
                            max_units = int(max_units)
                            if min_units < 0 or max_units < 0:
                                raise ValueError("Min/Max units cannot be negative")
                            if min_units >= max_units and max_units != 0:
                                raise ValueError("Min must be less than Max")

                            self.items[item_id] = {
                                "name": name, "location": location, "units": units,
                                "min_units": min_units, "max_units": max_units,
                                "price": price,
                                "last_modified_by": self.current_user
                            }
                            with sqlite3.connect("inventory.db") as conn:
                                c = conn.cursor()
                                c.execute("INSERT INTO items (item_id, name, location, units, min_units, max_units, price, last_modified_by) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                                          (item_id, name, location, units, min_units, max_units, price, self.current_user))
                                if self.scanned_barcode:
                                    c.execute("INSERT INTO comments (item_id, comment) VALUES (?, ?)",
                                              (item_id, f"Barcode/QR: {self.scanned_barcode}"))
                                    print(f"Added barcode/QR {self.scanned_barcode} as comment for {item_id}")
                                    self.scanned_barcode = None
                                    self.barcode_label.config(text="Scanned Barcode/QR: None")
                                conn.commit()
                            self.log_move(item_id, "Add Item", units, None, location)
                            print(f"Added new item {item_id} with {units} units, price ${price}, min/max {min_units}/{max_units}")
                            self.update_display(highlight_item=item_id, action="add")
                            dialog.destroy()
                            self.name_entry.delete(0, tk.END)
                            self.loc_entry.delete(0, tk.END)
                            self.units_entry.delete(0, tk.END)
                            self.price_entry.delete(0, tk.END)
                        except ValueError as e:
                            messagebox.showerror("Error", str(e) or "Min/Max must be valid numbers")
                        except sqlite3.Error as e:
                            messagebox.showerror("Error", f"Database error: {e}")

                    ttk.Button(dialog, text="Save", command=save_new_item).pack(pady=5)
                    ttk.Button(dialog, text="Cancel", command=dialog.destroy).pack(pady=5)

                self.verify_password(show_min_max_dialog)
                return

            self.name_entry.delete(0, tk.END)
            self.loc_entry.delete(0, tk.END)
            self.units_entry.delete(0, tk.END)
            self.price_entry.delete(0, tk.END)
        except ValueError as e:
            messagebox.showerror("Error", str(e) or "Units must be an integer and Price must be a number")
        except sqlite3.Error as e:
            messagebox.showerror("Error", f"Database error: {e}")

    def move_units(self):
        print("Moving units...")
        selection = self.inventory_list.curselection()
        if not selection:
            messagebox.showerror("Error", "Please select an item from the list to move")
            return
        
        index = selection[0]
        item_text = self.inventory_list.get(index)
        item_parts = item_text.split(" @ ")
        name = item_parts[0].split(" (")[0]
        location = item_parts[1].split(":")[0]
        item_id = f"{name}_{location}"

        units = self.move_units_entry.get().strip()
        new_location = self.new_loc_entry.get().strip().upper()
        if not (units and new_location):
            print("Missing units or new location")
            messagebox.showerror("Error", "Units to Move and New Location are required")
            return
        
        try:
            units = int(units)
            if units < 0:
                raise ValueError("Units cannot be negative")
            if item_id not in self.items or self.items[item_id]["units"] < units:
                messagebox.showerror("Error", "Not enough units or item not found")
                return

            if location == self.SOLD_LOCATION and new_location != self.WH_LOCATION:
                messagebox.showerror("Error", "Items in SOLD can only be moved to WH")
                return

            new_item_id = f"{name}_{new_location}"
            if new_location == self.VARIANCE_LOCATION:
                dialog = ttk.Frame(self.root)
                dialog.place(relx=0.5, rely=0.5, anchor="center")
                ttk.Label(dialog, text=f"Moving {units} units of '{name}' to VARIANCE").pack(pady=5)
                ttk.Label(dialog, text="PLEASE EXPLAIN WHY PRODUCT IS BEING MOVED HERE").pack(pady=5)
                notes_entry = ttk.Entry(dialog, width=50)
                notes_entry.pack(pady=5)

                def save_variance_move():
                    notes = notes_entry.get().strip()
                    if not notes:
                        messagebox.showerror("Error", "Notes are required when moving to VARIANCE")
                        return
                    dialog.destroy()
                    self._complete_move(name, location, new_location, units, None, None, notes)

                ttk.Button(dialog, text="Save", command=save_variance_move).pack(pady=5)
                ttk.Button(dialog, text="Cancel", command=dialog.destroy).pack(pady=5)
            elif new_item_id not in self.items and new_location not in [self.SOLD_LOCATION, self.DAMAGED_LOCATION]:
                def show_new_location_dialog():
                    dialog = ttk.Frame(self.root)
                    dialog.place(relx=0.5, rely=0.5, anchor="center")
                    ttk.Label(dialog, text=f"Set Min/Max for '{name}' at '{new_location}'").pack(pady=5)

                    ttk.Label(dialog, text="Min Units:").pack(pady=5)
                    min_entry = ttk.Entry(dialog)
                    min_entry.pack(pady=5)

                    ttk.Label(dialog, text="Max Units:").pack(pady=5)
                    max_entry = ttk.Entry(dialog)
                    max_entry.pack(pady=5)

                    def save_new_location():
                        try:
                            min_units = min_entry.get().strip()
                            max_units = max_entry.get().strip()
                            if not (min_units and max_units):
                                raise ValueError("Min and Max units are required for new locations")
                            min_units = int(min_units)
                            max_units = int(max_units)
                            if min_units < 0 or max_units < 0:
                                raise ValueError("Min/Max units cannot be negative")
                            if min_units >= max_units and max_units != 0:
                                raise ValueError("Min must be less than Max")
                            dialog.destroy()
                            self._complete_move(name, location, new_location, units, min_units, max_units)
                        except ValueError as e:
                            messagebox.showerror("Error", str(e) or "Min/Max must be valid numbers")

                    ttk.Button(dialog, text="Save", command=save_new_location).pack(pady=5)
                    ttk.Button(dialog, text="Cancel", command=dialog.destroy).pack(pady=5)

                self.verify_password(show_new_location_dialog)
            else:
                self._complete_move(name, location, new_location, units, None, None)

        except ValueError as e:
            messagebox.showerror("Error", str(e) or "Units must be a number")

    def _complete_move(self, name, old_location, new_location, units, new_min=None, new_max=None, notes=None):
        print(f"Completing move: {name} from {old_location} to {new_location}, {units} units")
        try:
            old_item_id = f"{name}_{old_location}"
            new_item_id = f"{name}_{new_location}"
            self.items[old_item_id]["units"] -= units
            self.items[old_item_id]["last_modified_by"] = self.current_user

            if new_item_id in self.items:
                self.items[new_item_id]["units"] += units
                self.items[new_item_id]["last_modified_by"] = self.current_user
            else:
                min_units = new_min if new_min is not None else 0
                max_units = new_max if new_max is not None else units * 2
                price = self.items[old_item_id]["price"]
                self.items[new_item_id] = {
                    "name": name, "location": new_location, "units": units,
                    "min_units": min_units, "max_units": max_units,
                    "price": price,
                    "last_modified_by": self.current_user
                }

            with sqlite3.connect("inventory.db") as conn:
                c = conn.cursor()
                c.execute("INSERT OR REPLACE INTO items (item_id, name, location, units, min_units, max_units, price, last_modified_by) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                          (new_item_id, name, new_location, self.items[new_item_id]["units"],
                           self.items[new_item_id]["min_units"], self.items[new_item_id]["max_units"],
                           self.items[new_item_id]["price"], self.current_user))
                c.execute("UPDATE items SET units = ?, last_modified_by = ? WHERE item_id = ?",
                          (self.items[old_item_id]["units"], self.current_user, old_item_id))
                print(f"Updated {old_item_id} to {self.items[old_item_id]['units']} units in database")

                if new_location == self.SOLD_LOCATION:
                    c.execute("INSERT INTO request_orders (item_id, name, units, status) VALUES (?, ?, ?, ?)",
                              (f"{name}_{self.WH_LOCATION}", name, units, "Pending"))
                    messagebox.showinfo("RO Created", f"Request Order created for {units} units of {name} to WH")
                if new_location == self.VARIANCE_LOCATION and notes:
                    c.execute("INSERT INTO comments (item_id, comment) VALUES (?, ?)",
                              (new_item_id, f"Variance Note: {notes}"))

                conn.commit()

            self.log_move(new_item_id, "Move", units, old_location, new_location)
            self.update_display()
            self.clear_move_fields()
        except sqlite3.Error as e:
            messagebox.showerror("Error", f"Database error: {e}")

    def handle_scan_add(self, event):
        print("Barcode/QR scanned in Add Item section...")
        code = self.name_entry.get().strip()
        if not code:
            print("No barcode/QR input in Add Item")
            return
        self.process_barcode(code)
        self.name_entry.delete(0, tk.END)
        self.loc_entry.delete(0, tk.END)
        self.units_entry.delete(0, tk.END)
        self.price_entry.delete(0, tk.END)

    def handle_scan_move(self, event):
        print("Handling input in Move/Search section...")
        search_term = self.move_name_entry.get().strip()
        if not search_term:
            print("No input in Move/Search")
            self.update_display()
            return
        
        if ':' in search_term or ',' in search_term:
            print("Detected barcode/QR input")
            self.process_barcode(search_term)
        else:
            print(f"Performing search for: {search_term}")
            self.search_items(search_term)

    def process_barcode(self, code):
        print(f"Processing barcode/QR: {code}")
        self.scanned_barcode = code
        self.barcode_label.config(text=f"Scanned Barcode/QR: {code}")
        
        barcode_frame = ttk.Frame(self.root)
        barcode_frame.grid(row=1, column=0, columnspan=2, pady=5)
        self.barcode_label = ttk.Label(barcode_frame, text=f"Scanned Barcode/QR: {code}", font=("Arial", 10))
        self.barcode_label.pack(side=tk.LEFT, padx=5)

        def clear_barcode():
            self.scanned_barcode = None
            self.barcode_label.config(text="Scanned Barcode/QR: None")
            clear_button.destroy()

        clear_button = ttk.Button(barcode_frame, text="Clear Barcode/QR", command=clear_barcode)
        clear_button.pack(side=tk.LEFT)

        try:
            with sqlite3.connect("inventory.db") as conn:
                c = conn.cursor()
                c.execute("SELECT item_id, name, units, location FROM items WHERE item_id = ?", (code,))
                result = c.fetchone()
                if result:
                    item_id, name, units, location = result
                    print(f"Found item: {name} at {location}, Units: {units}")
                    if location != self.RECEIVING_LOCATION:
                        self.items[item_id]["units"] += 1
                        self.items[item_id]["last_modified_by"] = self.current_user
                        c.execute("UPDATE items SET units = ?, last_modified_by = ? WHERE item_id = ?",
                                  (self.items[item_id]["units"], self.current_user, item_id))
                        conn.commit()
                        self.log_move(item_id, "Add Units (Scan)", 1, location, location)
                        self.update_display(highlight_item=item_id, action="add")
                    else:
                        messagebox.showinfo("Scan Result", f"Product: {name} at RCV\nUse 'Add Bulk Units' for bulk additions")
                        self.move_name_entry.delete(0, tk.END)
                        self.move_name_entry.insert(0, name)
                    return

                qr_data = {}
                if ':' in code or ',' in code:
                    try:
                        pairs = code.split(',')
                        for pair in pairs:
                            if ':' in pair:
                                key, value = pair.split(':', 1)
                                qr_data[key.strip().lower()] = value.strip()
                    except ValueError:
                        print(f"Failed to parse QR code as key-value pairs: {code}")

                if 'name' in qr_data:
                    name = qr_data['name']
                    self.name_entry.delete(0, tk.END)
                    self.name_entry.insert(0, name)
                    if 'location' in qr_data:
                        self.loc_entry.delete(0, tk.END)
                        self.loc_entry.insert(0, qr_data['location'])
                    self.name_entry.focus_set()
                    print(f"QR code parsed: name={name}, location={qr_data.get('location', 'N/A')}")
                    return

                c.execute("SELECT item_id FROM comments WHERE comment = ?", (f"Barcode/QR: {code}",))
                comment_result = c.fetchone()
                if comment_result:
                    item_id = comment_result[0]
                    c.execute("SELECT name, units, location FROM items WHERE item_id = ?", (item_id,))
                    item_result = c.fetchone()
                    if item_result:
                        name, units, location = item_result
                        print(f"Barcode/QR {code} found in comments: {name} at {location}")
                        if location != self.RECEIVING_LOCATION:
                            self.items[item_id]["units"] += 1
                            self.items[item_id]["last_modified_by"] = self.current_user
                            c.execute("UPDATE items SET units = ?, last_modified_by = ? WHERE item_id = ?",
                                      (self.items[item_id]["units"], self.current_user, item_id))
                            conn.commit()
                            self.log_move(item_id, "Add Units (Scan)", 1, location, location)
                            self.update_display(highlight_item=item_id, action="add")
                        else:
                            messagebox.showinfo("Scan Result", f"Product: {name} at RCV\nUse 'Add Bulk Units' for bulk additions")
                        self.move_name_entry.delete(0, tk.END)
                        self.move_name_entry.insert(0, name)
                        return
                    else:
                        print(f"Barcode/QR {code} in comments but item not found")
                        messagebox.showinfo("Scan Result", f"Barcode/QR {code} found in comments but item missing")
                else:
                    print(f"Barcode/QR {code} not found, preparing Add Item section")
                    self.name_entry.delete(0, tk.END)
                    self.loc_entry.delete(0, tk.END)
                    self.units_entry.delete(0, tk.END)
                    self.price_entry.delete(0, tk.END)
                    self.name_entry.focus_set()

        except sqlite3.Error as e:
            print(f"Database error during scan: {e}")
            messagebox.showerror("Error", f"Database error: {e}")
            clear_button.destroy()

    def search_items(self, search_term):
        print(f"Searching items for: {search_term}")
        try:
            with sqlite3.connect("inventory.db") as conn:
                c = conn.cursor()
                c.execute("SELECT item_id, name, location, units, min_units, max_units, price, last_modified_by FROM items WHERE name LIKE ?",
                          (f"%{search_term}%",))
                search_results = c.fetchall()

                if not search_results:
                    messagebox.showinfo("Search Result", f"No items found matching '{search_term}'")
                    self.update_display()
                    return

                self.inventory_list.delete(0, tk.END)
                for item in search_results:
                    item_id, name, location, units, min_units, max_units, price, last_modified_by = item
                    display_text = f"{name} @ {location}: {units} units (Min: {min_units}, Max: {max_units}, Price: ${price:.2f}, Last Modified By: {last_modified_by})"
                    self.inventory_list.insert(tk.END, display_text)

        except sqlite3.Error as e:
            print(f"Database error during search: {e}")
            messagebox.showerror("Error", f"Database error: {e}")

    def add_bulk_units(self):
        print("Opening bulk units dialog...")
        dialog = ttk.Frame(self.root)
        dialog.place(relx=0.5, rely=0.5, anchor="center")
        ttk.Label(dialog, text="Bulk Receiving (RCV Location Only)", font=("Arial", 12, "bold")).pack(pady=5)

        ttk.Label(dialog, text="Scan Barcode/QR (Optional):").pack(pady=5)
        barcode_frame = ttk.Frame(dialog)
        barcode_frame.pack(pady=5)
        scan_entry = ttk.Entry(barcode_frame)
        scan_entry.pack(side=tk.LEFT, padx=(0, 5))
        scan_entry.focus_set()
        scan_entry.bind("<Return>", lambda event: self.process_bulk_scan(event, scan_entry, name_entry, units_entry, price_entry, received_items, dialog))

        def clear_barcode():
            scan_entry.delete(0, tk.END)
            scan_entry.focus_set()

        ttk.Button(barcode_frame, text="Clear Barcode/QR", command=clear_barcode).pack(side=tk.LEFT)

        ttk.Label(dialog, text="Name:").pack(pady=5)
        name_entry = ttk.Entry(dialog)
        name_entry.pack(pady=5)

        ttk.Label(dialog, text="Units to Add:").pack(pady=5)
        units_entry = ttk.Entry(dialog)
        units_entry.pack(pady=5)

        ttk.Label(dialog, text="Price ($):").pack(pady=5)
        price_entry = ttk.Entry(dialog)
        price_entry.pack(pady=5)

        received_items = []

        def process_bulk_scan(event=None, scan_entry=scan_entry, name_entry=name_entry, units_entry=units_entry, price_entry=price_entry, received_items=received_items, dialog=dialog):
            code = scan_entry.get().strip()
            name = name_entry.get().strip()
            units = units_entry.get().strip()
            price = price_entry.get().strip()

            if code and not name:
                try:
                    with sqlite3.connect("inventory.db") as conn:
                        c = conn.cursor()
                        c.execute("SELECT name FROM items WHERE item_id = ?", (code,))
                        result = c.fetchone()
                        if result:
                            name = result[0]
                            name_entry.delete(0, tk.END)
                            name_entry.insert(0, name)
                            return

                        c.execute("SELECT item_id FROM comments WHERE comment = ?", (f"Barcode/QR: {code}",))
                        comment_result = c.fetchone()
                        if comment_result:
                            item_id = comment_result[0]
                            c.execute("SELECT name FROM items WHERE item_id = ?", (item_id,))
                            item_result = c.fetchone()
                            if item_result:
                                name = item_result[0]
                                name_entry.delete(0, tk.END)
                                name_entry.insert(0, name)
                                return
                except sqlite3.Error as e:
                    messagebox.showerror("Error", f"Database error: {e}")
                    return

            if not (name and units and price):
                messagebox.showerror("Error", "Name, Units, and Price are required")
                return
            
            try:
                units = int(units)
                price = float(price)
                if units <= 0:
                    raise ValueError("Units must be positive")
                if price < 0:
                    raise ValueError("Price cannot be negative")

                with sqlite3.connect("inventory.db") as conn:
                    c = conn.cursor()
                    item_id = f"{name}_{self.RECEIVING_LOCATION}"
                    c.execute("SELECT name, units FROM items WHERE item_id = ?", (item_id,))
                    result = c.fetchone()
                    if result:
                        existing_name, current_units = result
                        new_units = current_units + units
                        self.items[item_id]["units"] = new_units
                        self.items[item_id]["last_modified_by"] = self.current_user
                        c.execute("UPDATE items SET units = ?, last_modified_by = ? WHERE item_id = ?",
                                  (new_units, self.current_user, item_id))
                        conn.commit()
                        self.log_move(item_id, "Bulk Add Units", units, self.RECEIVING_LOCATION, self.RECEIVING_LOCATION)
                        received_items.append(f"{existing_name}: {units} units added (Total: {new_units})")
                        print(f"Bulk added {units} units to existing {item_id}, total: {new_units}")
                    else:
                        self.items[item_id] = {
                            "name": name, "location": self.RECEIVING_LOCATION, "units": units,
                            "min_units": 0, "max_units": units * 2,
                            "price": price,
                            "last_modified_by": self.current_user
                        }
                        c.execute("INSERT INTO items (item_id, name, location, units, min_units, max_units, price, last_modified_by) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                                  (item_id, name, self.RECEIVING_LOCATION, units, 0, units * 2, price, self.current_user))
                        if code:
                            c.execute("INSERT INTO comments (item_id, comment) VALUES (?, ?)",
                                      (item_id, f"Barcode/QR: {code}"))
                        conn.commit()
                        self.log_move(item_id, "Bulk Add Item", units, None, self.RECEIVING_LOCATION)
                        received_items.append(f"{name}: {units} units added (New in RCV, Price: ${price:.2f})")
                        print(f"Bulk created new item {item_id} with {units} units, price ${price}")

                scan_entry.delete(0, tk.END)
                name_entry.delete(0, tk.END)
                units_entry.delete(0, tk.END)
                price_entry.delete(0, tk.END)
                self.update_display()
                messagebox.showinfo("Bulk Add", f"Added {units} units to {name} in RCV at ${price:.2f}")
            except ValueError as e:
                messagebox.showerror("Error", str(e) or "Units must be a positive integer and Price must be a number")
            except sqlite3.Error as e:
                messagebox.showerror("Error", f"Database error: {e}")

        ttk.Button(dialog, text="Add", command=process_bulk_scan).pack(pady=5)

        def close_bulk():
            if received_items:
                messagebox.showinfo("Bulk Receiving Summary", "\n".join(received_items))
            dialog.destroy()

        ttk.Button(dialog, text="Close", command=close_bulk).pack(pady=5)

    def delete_item(self):
        print("Moving item to Recycle Bin...")
        selection = self.inventory_list.curselection()
        if not selection:
            messagebox.showerror("Error", "Please select an item to delete")
            return
        index = selection[0]
        item_text = self.inventory_list.get(index)
        item_parts = item_text.split(" @ ")
        name = item_parts[0].split(" (")[0]
        location = item_parts[1].split(":")[0]
        item_id = f"{name}_{location}"
        
        if item_id not in self.items or location == self.RECYCLE_BIN_LOCATION:
            messagebox.showerror("Error", "Cannot delete this item or already in Recycle Bin")
            return

        if messagebox.askyesno("Confirm", f"Move {name} @ {location} to Recycle Bin?"):
            units = self.items[item_id]["units"]
            new_item_id = f"{name}_{self.RECYCLE_BIN_LOCATION}"
            
            try:
                with sqlite3.connect("inventory.db") as conn:
                    c = conn.cursor()
                    c.execute("INSERT OR REPLACE INTO items (item_id, name, location, units, min_units, max_units, price, last_modified_by) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                            (new_item_id, name, self.RECYCLE_BIN_LOCATION, units, 
                             self.items[item_id]["min_units"], self.items[item_id]["max_units"],
                             self.items[item_id]["price"], self.current_user))
                    c.execute("DELETE FROM items WHERE item_id = ?", (item_id,))
                    conn.commit()
                
                self.items[new_item_id] = self.items[item_id].copy()
                self.items[new_item_id]["location"] = self.RECYCLE_BIN_LOCATION
                self.items[new_item_id]["last_modified_by"] = self.current_user
                del self.items[item_id]
                
                self.log_move(new_item_id, "Moved to Recycle Bin", units, location, self.RECYCLE_BIN_LOCATION)
                self.update_display(highlight_item=new_item_id, action="remove")
                
            except sqlite3.Error as e:
                messagebox.showerror("Error", f"Database error: {e}")

    def update_display(self, highlight_item=None, action=None):
        self.inventory_list.delete(0, tk.END)
        sorted_items = sorted(
            self.items.values(),
            key=lambda x: (x["units"] / x["max_units"] if x["max_units"] > 0 else 0)
        )
        pie_items = sorted_items[:10]
        pie_total_units = sum(item["units"] for item in pie_items)
        pie_item_ids = {f"{item['name']}_{item['location']}" for item in pie_items}

        if highlight_item and highlight_item in self.items:
            highlighted = self.items[highlight_item]
            sorted_items = [highlighted] + [item for item in sorted_items if f"{item['name']}_{item['location']}" != highlight_item]

        for item in sorted_items:
            item_id = f"{item['name']}_{item['location']}"
            if item_id in pie_item_ids and pie_total_units > 0:
                percentage = (item["units"] / pie_total_units) * 100
                display_text = f"{item['name']} ({percentage:.1f}%) @ {item['location']}: {item['units']} units (Min: {item['min_units']}, Max: {item['max_units']}, Price: ${item['price']:.2f}, Last Modified By: {item['last_modified_by']})"
            else:
                display_text = f"{item['name']} @ {item['location']}: {item['units']} units (Min: {item['min_units']}, Max: {item['max_units']}, Price: ${item['price']:.2f}, Last Modified By: {item['last_modified_by']})"
            self.inventory_list.insert(tk.END, display_text)
            
            if highlight_item == item_id:
                if action == "add":
                    self.inventory_list.itemconfig(0, {'bg': 'lightgreen'})
                elif action == "remove":
                    self.inventory_list.itemconfig(0, {'bg': 'salmon'})

    def clear_move_fields(self):
        self.move_name_entry.delete(0, tk.END)
        self.move_units_entry.delete(0, tk.END)
        self.new_loc_entry.delete(0, tk.END)

    def export_to_csv(self):
        print("Exporting to CSV...")
        try:
            with open("inventory_export.csv", "w", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(["Name", "Location", "Units", "Min Units", "Max Units", "Price", "Last Modified By"])
                for item in self.items.values():
                    writer.writerow([item["name"], item["location"], item["units"], item["min_units"], item["max_units"], item["price"], item["last_modified_by"]])
            messagebox.showinfo("Export", "Inventory exported to inventory_export.csv")
        except IOError as e:
            print(f"Failed to export CSV: {e}")
            messagebox.showerror("Error", f"File error: {e}")

    def view_totals(self):
        print("Viewing totals...")
        totals_by_location = {}
        totals_by_product = {}
        grand_total = 0
        total_value = 0.0
        pending_ros = 0
        for item in self.items.values():
            totals_by_location[item["location"]] = totals_by_location.get(item["location"], 0) + item["units"]
            totals_by_product[item["name"]] = totals_by_product.get(item["name"], 0) + item["units"]
            grand_total += item["units"]
            total_value += item["units"] * item["price"]

        try:
            with sqlite3.connect("inventory.db") as conn:
                c = conn.cursor()
                c.execute("SELECT SUM(units) FROM request_orders WHERE status = 'Pending'")
                pending_ros = c.fetchone()[0] or 0
        except sqlite3.Error as e:
            print(f"Failed to fetch RO totals: {e}")

        dialog = ttk.Frame(self.root)
        dialog.place(relx=0.5, rely=0.5, anchor="center")
        ttk.Label(dialog, text="By Location:", font=("Arial", 12, "bold")).pack(pady=5)
        for loc, total in sorted(totals_by_location.items()):
            ttk.Label(dialog, text=f"{loc}: {total} units").pack()
        ttk.Label(dialog, text="By Product:", font=("Arial", 12, "bold")).pack(pady=5)
        for prod, total in sorted(totals_by_product.items()):
            ttk.Label(dialog, text=f"{prod}: {total} units").pack()
        ttk.Label(dialog, text=f"Grand Total: {grand_total} units", font=("Arial", 12)).pack(pady=5)
        ttk.Label(dialog, text=f"Total Inventory Value: ${total_value:.2f}", font=("Arial", 12)).pack(pady=5)
        ttk.Label(dialog, text=f"Pending ROs to WH: {pending_ros} units", font=("Arial", 12)).pack(pady=5)
        ttk.Button(dialog, text="Close", command=dialog.destroy).pack(pady=5)

    def view_request_orders(self):
        print("Viewing request orders...")
        try:
            with sqlite3.connect("inventory.db") as conn:
                c = conn.cursor()
                c.execute("SELECT ro_id, name, units, status FROM request_orders WHERE status = 'Pending'")
                ros = c.fetchall()
                if not ros:
                    messagebox.showinfo("Request Orders", "No pending Request Orders.")
                    return

                dialog = ttk.Frame(self.root)
                dialog.place(relx=0.5, rely=0.5, anchor="center")
                ttk.Label(dialog, text="Pending Request Orders to WH:", font=("Arial", 12, "bold")).pack(pady=5)
                for ro_id, name, units, status in ros:
                    ttk.Label(dialog, text=f"RO #{ro_id}: {name} - {units} units ({status})").pack()

                def clear_ros():
                    c.execute("DELETE FROM request_orders WHERE status = 'Pending'")
                    conn.commit()
                    dialog.destroy()
                    messagebox.showinfo("RO Cleared", "Pending Request Orders cleared.")

                ttk.Button(dialog, text="Clear All ROs", command=clear_ros).pack(pady=5)
                ttk.Button(dialog, text="Close", command=dialog.destroy).pack(pady=5)
        except sqlite3.Error as e:
            messagebox.showerror("Error", f"Database error: {e}")

    def view_variance(self):
        print("Viewing variance inventory...")
        try:
            with sqlite3.connect("inventory.db") as conn:
                c = conn.cursor()
                c.execute("SELECT item_id, name, units, price FROM items WHERE location = ?", (self.VARIANCE_LOCATION,))
                variance_items = c.fetchall()
                if not variance_items:
                    messagebox.showinfo("Variance Inventory", "No items in VARIANCE location.")
                    return

                dialog = ttk.Frame(self.root)
                dialog.place(relx=0.5, rely=0.5, anchor="center")
                ttk.Label(dialog, text="Variance Inventory:", font=("Arial", 12, "bold")).pack(pady=5)
                for item_id, name, units, price in variance_items:
                    ttk.Label(dialog, text=f"{name} - {units} units (Price: ${price:.2f})").pack()
                    c.execute("SELECT comment FROM comments WHERE item_id = ? AND comment LIKE 'Variance Note:%'", (item_id,))
                    comments = c.fetchall()
                    for comment in comments:
                        ttk.Label(dialog, text=f"  Note: {comment[0].replace('Variance Note: ', '')}").pack()

                ttk.Button(dialog, text="Close", command=dialog.destroy).pack(pady=5)
        except sqlite3.Error as e:
            messagebox.showerror("Error", f"Database error: {e}")

    def view_low_inventory_pie(self):
        print("Viewing low inventory pie...")
        all_sorted_items = sorted(
            [item for item in self.items.values() if item["location"] != self.SOLD_LOCATION],
            key=lambda x: (x["units"] / x["max_units"] if x["max_units"] > 0 else 0)
        )
        sorted_items = all_sorted_items[:10]
        if not sorted_items:
            messagebox.showinfo("Info", "No items to display (excluding SOLD).")
            return
        
        sizes = [item["units"] for item in sorted_items]
        total_units = sum(sizes)
        labels = [f"{item['name']} @ {item['location']} ({item['units']} units, ${item['price']:.2f}, {item['units']/total_units*100:.1f}%)"
                  for item in sorted_items]
        
        colors = []
        for item in sorted_items:
            if item["max_units"] == 0:
                percentage = 0
            else:
                percentage = (item["units"] / item["max_units"]) * 100
            
            if 90 <= percentage <= 100:
                colors.append('green')
            elif 60 <= percentage <= 89:
                colors.append('#D2B48C')
            elif 40 <= percentage <= 59:
                colors.append('yellow')
            else:
                colors.append('red')

        plt.figure(figsize=(12, 10))
        wedges, texts, autotexts = plt.pie(
            sizes,
            colors=colors,
            autopct='%1.1f%%',
            startangle=90,
            labeldistance=1.1,
            pctdistance=0.85,
            textprops={'fontsize': 12},
            wedgeprops={'edgecolor': 'black', 'linewidth': 2}
        )

        plt.legend(wedges, labels, title="Items", loc="center left", bbox_to_anchor=(1, 0, 0.5, 1), fontsize=12)
        plt.title("Top 10 Low Inventory Items by Color Priority (Excluding SOLD)", pad=20, fontsize=14)
        plt.axis('equal')
        plt.tight_layout()
        plt.show()

    def modify_min_max(self):
        print("Modifying min/max...")
        selection = self.inventory_list.curselection()
        if not selection:
            messagebox.showerror("Error", "Please select an item to modify")
            return
        index = selection[0]
        item_text = self.inventory_list.get(index)
        item_parts = item_text.split(" @ ")
        name = item_parts[0].split(" (")[0]
        location = item_parts[1].split(":")[0]
        item_id = f"{name}_{location}"
        item = self.items[item_id]

        def show_modify_dialog():
            dialog = ttk.Frame(self.root)
            dialog.place(relx=0.5, rely=0.5, anchor="center")
            ttk.Label(dialog, text=f"Modify Min/Max for {name} @ {location}").pack(pady=5)
            min_entry = ttk.Entry(dialog)
            min_entry.insert(0, str(item["min_units"]))
            min_entry.pack(pady=5)
            max_entry = ttk.Entry(dialog)
            max_entry.insert(0, str(item["max_units"]))
            max_entry.pack(pady=5)

            def save_min_max():
                try:
                    new_min = int(min_entry.get())
                    new_max = int(max_entry.get())
                    if new_min < 0 or new_max < 0:
                        raise ValueError("Min/Max units cannot be negative")
                    if new_min >= new_max and new_max != 0:
                        raise ValueError("Min must be less than Max")
                    self.items[item_id]["min_units"] = new_min
                    self.items[item_id]["max_units"] = new_max
                    self.items[item_id]["last_modified_by"] = self.current_user
                    with sqlite3.connect("inventory.db") as conn:
                        c = conn.cursor()
                        c.execute("UPDATE items SET min_units = ?, max_units = ?, last_modified_by = ? WHERE item_id = ?",
                                  (new_min, new_max, self.current_user, item_id))
                        conn.commit()
                    self.log_move(item_id, "Modify Min/Max", 0, location, location)
                    self.update_display()
                    dialog.destroy()
                except ValueError as e:
                    messagebox.showerror("Error", str(e) or "Min/Max must be numbers")
                except sqlite3.Error as e:
                    messagebox.showerror("Error", f"Database error: {e}")

            ttk.Button(dialog, text="Save", command=save_min_max).pack(pady=5)
            ttk.Button(dialog, text="Cancel", command=dialog.destroy).pack(pady=5)

        self.verify_password(show_modify_dialog)

    def show_comments_dialog(self, event):
        selection = self.inventory_list.curselection()
        if not selection:
            return
        index = selection[0]
        item_text = self.inventory_list.get(index)
        item_parts = item_text.split(" @ ")
        name = item_parts[0].split(" (")[0]
        location = item_parts[1].split(":")[0]
        item_id = f"{name}_{location}"
        item = self.items[item_id]

        dialog = ttk.Frame(self.root)
        dialog.place(relx=0.5, rely=0.5, anchor="center")
        ttk.Label(dialog, text=f"Comments for {item['name']} @ {item['location']} (Price: ${item['price']:.2f})").pack(pady=5)
        comments_text = tk.Text(dialog, height=10, width=50)
        comments_text.pack(pady=5)

        with sqlite3.connect("inventory.db") as conn:
            c = conn.cursor()
            c.execute("SELECT comment FROM comments WHERE item_id = ?", (item_id,))
            for row in c.fetchall():
                comments_text.insert(tk.END, f"{row[0]}\n")
        comments_text.config(state="disabled")

        comment_entry = ttk.Entry(dialog, width=50)
        comment_entry.pack(pady=5)

        def save_comment():
            comment = comment_entry.get().strip()
            if comment:
                with sqlite3.connect("inventory.db") as conn:
                    c = conn.cursor()
                    c.execute("INSERT INTO comments (item_id, comment) VALUES (?, ?)", (item_id, f"{self.current_user}: {comment}"))
                    conn.commit()
                comments_text.config(state="normal")
                comments_text.insert(tk.END, f"{self.current_user}: {comment}\n")
                comments_text.config(state="disabled")
                comment_entry.delete(0, tk.END)

        ttk.Button(dialog, text="Save Comment", command=save_comment).pack(pady=5)
        ttk.Button(dialog, text="Close", command=dialog.destroy).pack(pady=5)

    def view_move_log(self):
        print("Viewing move log...")
        try:
            with sqlite3.connect("inventory.db") as conn:
                c = conn.cursor()
                c.execute("SELECT item_id, username, action, units, old_location, new_location, timestamp FROM moves ORDER BY timestamp DESC")
                moves = c.fetchall()
                if not moves:
                    messagebox.showinfo("Move Log", "No moves recorded.")
                    return

                dialog = ttk.Frame(self.root)
                dialog.place(relx=0.5, rely=0.5, anchor="center")
                ttk.Label(dialog, text="Move Log", font=("Arial", 12, "bold")).pack(pady=5)
                log_text = tk.Text(dialog, height=15, width=80)
                log_text.pack(pady=5)
                for item_id, username, action, units, old_loc, new_loc, timestamp in moves:
                    old_loc = old_loc if old_loc else "N/A"
                    new_loc = new_loc if new_loc else "N/A"
                    log_text.insert(tk.END, f"{timestamp} - {username}: {action} {units} units of {item_id} from {old_loc} to {new_loc}\n")
                log_text.config(state="disabled")
                ttk.Button(dialog, text="Close", command=dialog.destroy).pack(pady=5)
        except sqlite3.Error as e:
            messagebox.showerror("Error", f"Database error: {e}")

    def view_recycle_bin(self):
        print("Viewing Recycle Bin...")
        try:
            with sqlite3.connect("inventory.db") as conn:
                c = conn.cursor()
                c.execute("SELECT item_id, name, units, price FROM items WHERE location = ?", (self.RECYCLE_BIN_LOCATION,))
                recycle_items = c.fetchall()
                
                if not recycle_items:
                    messagebox.showinfo("Recycle Bin", "Recycle Bin is empty.")
                    return

                dialog = ttk.Frame(self.root)
                dialog.place(relx=0.5, rely=0.5, anchor="center")
                ttk.Label(dialog, text="Recycle Bin Contents:", font=("Arial", 12, "bold")).pack(pady=5)
                
                recycle_list = tk.Listbox(dialog, height=10, width=50, selectmode=tk.SINGLE)
                recycle_list.pack(pady=5)
                for item_id, name, units, price in recycle_items:
                    recycle_list.insert(tk.END, f"{name} - {units} units (Price: ${price:.2f})")

                def restore_item():
                    selection = recycle_list.curselection()
                    if not selection:
                        messagebox.showerror("Error", "Please select an item to restore")
                        return
                    index = selection[0]
                    item_text = recycle_list.get(index)
                    name = item_text.split(" - ")[0]
                    old_item_id = f"{name}_{self.RECYCLE_BIN_LOCATION}"
                    
                    restore_dialog = ttk.Frame(self.root)
                    restore_dialog.place(relx=0.5, rely=0.5, anchor="center")
                    ttk.Label(restore_dialog, text=f"Restore {name} to:").pack(pady=5)
                    loc_entry = ttk.Entry(restore_dialog)
                    loc_entry.pack(pady=5)
                    
                    def do_restore():
                        new_location = loc_entry.get().strip().upper()
                        if not new_location or new_location == self.RECYCLE_BIN_LOCATION:
                            messagebox.showerror("Error", "Please enter a valid location")
                            return
                        new_item_id = f"{name}_{new_location}"
                        
                        if new_item_id in self.items:
                            messagebox.showerror("Error", "Item already exists at this location")
                            return
                            
                        try:
                            with sqlite3.connect("inventory.db") as conn:
                                c = conn.cursor()
                                units = self.items[old_item_id]["units"]
                                c.execute("INSERT INTO items (item_id, name, location, units, min_units, max_units, price, last_modified_by) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                                        (new_item_id, name, new_location, units, 
                                         self.items[old_item_id]["min_units"], 
                                         self.items[old_item_id]["max_units"],
                                         self.items[old_item_id]["price"], 
                                         self.current_user))
                                c.execute("DELETE FROM items WHERE item_id = ?", (old_item_id,))
                                conn.commit()
                            
                            self.items[new_item_id] = self.items[old_item_id].copy()
                            self.items[new_item_id]["location"] = new_location
                            self.items[new_item_id]["last_modified_by"] = self.current_user
                            del self.items[old_item_id]
                            
                            self.log_move(new_item_id, "Restored from Recycle Bin", units, 
                                        self.RECYCLE_BIN_LOCATION, new_location)
                            self.update_display()
                            restore_dialog.destroy()
                            dialog.destroy()
                            self.view_recycle_bin()
                            
                        except sqlite3.Error as e:
                            messagebox.showerror("Error", f"Database error: {e}")

                    ttk.Button(restore_dialog, text="Restore", command=do_restore).pack(pady=5)
                    ttk.Button(restore_dialog, text="Cancel", command=restore_dialog.destroy).pack(pady=5)

                def permanent_delete():
                    selection = recycle_list.curselection()
                    if not selection:
                        messagebox.showerror("Error", "Please select an item to permanently delete")
                        return
                    index = selection[0]
                    item_text = recycle_list.get(index)
                    name = item_text.split(" - ")[0]
                    item_id = f"{name}_{self.RECYCLE_BIN_LOCATION}"
                    
                    if messagebox.askyesno("Confirm", f"Permanently delete {name} from Recycle Bin?"):
                        try:
                            with sqlite3.connect("inventory.db") as conn:
                                c = conn.cursor()
                                units = self.items[item_id]["units"]
                                c.execute("DELETE FROM items WHERE item_id = ?", (item_id,))
                                c.execute("DELETE FROM comments WHERE item_id = ?", (item_id,))
                                conn.commit()
                            
                            self.log_move(item_id, "Permanent Delete from Recycle Bin", units, 
                                        self.RECYCLE_BIN_LOCATION, None)
                            del self.items[item_id]
                            self.update_display()
                            dialog.destroy()
                            self.view_recycle_bin()
                            
                        except sqlite3.Error as e:
                            messagebox.showerror("Error", f"Database error: {e}")

                ttk.Button(dialog, text="Restore Item", command=restore_item).pack(pady=5)
                ttk.Button(dialog, text="Permanent Delete", command=permanent_delete).pack(pady=5)
                ttk.Button(dialog, text="Close", command=dialog.destroy).pack(pady=5)

        except sqlite3.Error as e:
            messagebox.showerror("Error", f"Database error: {e}")

    def view_sold_by_location(self):
        print("Viewing sold inventory by location...")
        try:
            with sqlite3.connect("inventory.db") as conn:
                c = conn.cursor()
                c.execute("SELECT name, units, price FROM items WHERE location = ? ORDER BY units DESC", (self.SOLD_LOCATION,))
                sold_items = c.fetchall()
                
                if not sold_items:
                    messagebox.showinfo("Sold Inventory", "No items in SOLD location.")
                    return

                dialog = ttk.Frame(self.root)
                dialog.place(relx=0.5, rely=0.5, anchor="center")
                ttk.Label(dialog, text="Sold Inventory by Location (Most to Least Sold):", font=("Arial", 12, "bold")).pack(pady=5)
                
                total_sold = sum(units for _, units, _ in sold_items)
                total_value = sum(units * price for _, units, price in sold_items)
                for name, units, price in sold_items:
                    ttk.Label(dialog, text=f"{name} @ SOLD: {units} units (Price: ${price:.2f})").pack()
                
                ttk.Label(dialog, text=f"Total Sold Units: {total_sold}", font=("Arial", 12)).pack(pady=5)
                ttk.Label(dialog, text=f"Total Sold Value: ${total_value:.2f}", font=("Arial", 12)).pack(pady=5)
                ttk.Button(dialog, text="Close", command=dialog.destroy).pack(pady=5)

        except sqlite3.Error as e:
            messagebox.showerror("Error", f"Database error: {e}")

if __name__ == "__main__":
    print("Entering main...")
    root = tk.Tk()
    app = InventoryApp(root)
    root.mainloop()
    print("App closed")
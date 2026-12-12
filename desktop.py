"""Optional Tk desktop interface for the same local accounts as Bhanu.py."""
import sqlite3
import tkinter as tk
from tkinter import ttk, messagebox

from bank import money


class Desktop:
    def __init__(self, root, bank):
        self.root, self.bank = root, bank
        root.title("Bhanu Bank • Practice simulator")
        root.minsize(750, 515)
        tk.Label(root, text="   Bhanu Bank     /     Local simulator", anchor="w",
                 font=("Helvetica", 18, "bold"), fg="white", bg="#143049", pady=18).pack(fill="x")
        self.body = ttk.Frame(root, padding=24)
        self.body.pack(fill="both", expand=True)
        self.welcome()

    def clear(self):
        for child in self.body.winfo_children():
            child.destroy()

    def field(self, parent, title, secret=False):
        ttk.Label(parent, text=title).pack(anchor="w", pady=(12, 4))
        entry = ttk.Entry(parent, width=29, show="*" if secret else "")
        entry.pack(fill="x")
        return entry

    def welcome(self):
        self.bank.logout()
        self.clear()
        ttk.Label(self.body, text="Use fictional details and a practice PIN. New accounts start at ₹0.",
                  wraplength=650).pack(anchor="w", pady=(0, 18))
        for creating in (False, True):
            title = "Create account" if creating else "Log in"
            box = ttk.LabelFrame(self.body, text=title, padding=18)
            box.pack(side="left", expand=True, fill="both", padx=6)
            identity = self.field(box, "Account holder name" if creating else "Account number")
            pin = self.field(box, "4-digit PIN", True)
            ttk.Button(box, text=title, command=lambda c=creating, i=identity, p=pin:
                       self.authenticate(c, i, p)).pack(pady=18, fill="x")

    def authenticate(self, creating, identity, pin):
        value = pin.get()
        pin.delete(0, "end")
        try:
            if creating:
                number = self.bank.create(identity.get(), value)
                identity.delete(0, "end")
                messagebox.showinfo("Account created", f"Save your account number to log in: {number}")
            else:
                self.bank.login(identity.get(), value)
                self.dashboard()
        except (ValueError, sqlite3.Error) as error:
            messagebox.showerror("Account", str(error))

    def dashboard(self):
        self.clear()
        top = ttk.Frame(self.body)
        top.pack(fill="x")
        ttk.Button(top, text="Log out", command=self.welcome).pack(side="right")
        self.heading = ttk.Label(top, font=("Helvetica", 16, "bold"), wraplength=520)
        self.heading.pack(side="left")
        form = ttk.Frame(self.body)
        form.pack(fill="x", pady=16)
        self.action = ttk.Combobox(form, values=("Deposit", "Withdraw", "Transfer"),
                                   state="readonly", width=12)
        self.action.current(0)
        self.action.pack(side="left", anchor="s")
        for title, key in (("Amount (₹)", "amount"), ("Recipient account", "target")):
            box = ttk.Frame(form)
            box.pack(side="left", padx=8, expand=True, fill="x")
            entry = self.field(box, title)
            entry.configure(width=15)
            setattr(self, key, entry)
        self.action.bind("<<ComboboxSelected>>", self.toggle)
        self.toggle()
        ttk.Button(form, text="Continue", command=self.submit).pack(side="right", anchor="s")
        self.mini = tk.BooleanVar(master=self.root, value=True)
        ttk.Checkbutton(self.body, text="Mini statement (last 5) • Uncheck for full history",
                        variable=self.mini, command=self.refresh).pack(anchor="w", pady=8)
        table = ttk.Frame(self.body)
        table.pack(fill="both", expand=True)
        columns = ("Local time", "Transaction", "Amount", "Balance")
        self.rows = ttk.Treeview(table, columns=columns, show="headings", height=8)
        for index, col in enumerate(columns):
            self.rows.heading(col, text=col)
            self.rows.column(col, width=170 if index < 2 else 145,
                             anchor="w" if index < 2 else "e")
        scroll = ttk.Scrollbar(table, command=self.rows.yview)
        self.rows.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.rows.pack(fill="both", expand=True)
        self.refresh()

    def toggle(self, event=None):
        self.target.configure(state="normal")
        self.target.delete(0, "end")
        if self.action.get() != "Transfer":
            self.target.configure(state="disabled")

    def refresh(self):
        name, balance = self.bank.summary()
        self.heading.configure(text=f"{name}  •  #{self.bank.current}  |  {money(balance)}")
        self.rows.delete(*self.rows.get_children())
        for date, detail, change, after in self.bank.history(5 if self.mini.get() else -1):
            self.rows.insert("", "end", values=(date, detail, money(change), money(after)))

    def submit(self):
        action, value, target = self.action.get(), self.amount.get(), self.target.get()
        destination = f" to #{target}" if action == "Transfer" else ""
        if not messagebox.askyesno("Confirm transaction", f"{action} ₹{value}{destination}?"):
            return
        try:
            self.bank.transact(action, value, target)
        except (ValueError, sqlite3.Error) as error:
            messagebox.showerror("Transaction declined", str(error))
            return
        self.amount.delete(0, "end")
        self.toggle()
        self.refresh()

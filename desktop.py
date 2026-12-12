"""Optional Tk desktop interface for the same local accounts as Bhanu.py."""
import sqlite3
import tkinter as tk
from tkinter import ttk, messagebox

from bank import money


class Desktop:
    def __init__(self, root, bank):
        self.root, self.bank = root, bank
        root.title("Bhanu Bank • Practice simulator")
        root.minsize(780, 600)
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

    def welcome(self, selected=None):
        self.bank.logout()
        self.clear()
        tabs = ttk.Notebook(self.body)
        tabs.pack(fill="both", expand=True)
        login = ttk.Frame(tabs, padding=16)
        create = ttk.Frame(tabs, padding=16)
        tabs.add(login, text="  Log in  ")
        tabs.add(create, text="  Create account  ")
        self.tabs = tabs
        self.saved = self.bank.accounts()
        labels = [f"#{number}   •   {name}" for number, name in self.saved]
        ttk.Label(login, text="Choose a practice account saved on this computer").pack(anchor="w")
        self.picker = ttk.Combobox(login, state="readonly", values=labels)
        self.picker.pack(fill="x", pady=8)
        self.pin = self.field(login, "4-digit PIN", True)
        self.picker.bind("<<ComboboxSelected>>", lambda event: self.pin.delete(0, "end"))
        self.pin.bind("<Return>", lambda event: self.sign_in())
        self.login_button = ttk.Button(login, text="Log in", command=self.sign_in)
        self.login_button.pack(pady=16, fill="x")
        if not labels:
            self.login_button.configure(state="disabled")
            ttk.Label(login, text="No saved accounts yet. Choose Create account.").pack()
            tabs.select(create)
        elif selected is not None:
            self.picker.current(next(i for i, row in enumerate(self.saved) if row[0] == selected))
            ttk.Label(login, text=f"Account #{selected} created and selected. Enter your PIN above.").pack()
            self.pin.focus_set()
        else:
            self.picker.set("Select your account…")
        ttk.Button(login, text="Refresh account list", command=self.welcome).pack(pady=8)

        ttk.Label(create, text="Use a fictional name and practice PIN. Names appear in the local account list.").pack(anchor="w")
        self.name = self.field(create, "Account holder name")
        self.new_pin = self.field(create, "New 4-digit PIN", True)
        self.confirm = self.field(create, "Confirm PIN", True)
        self.opening = self.field(create, "Opening deposit in ₹ (optional, leave blank for ₹0)")
        self.create_button = ttk.Button(create, text="Create account", command=self.register)
        self.create_button.pack(pady=12, fill="x")
        tabs.bind("<<NotebookTabChanged>>", self.clear_pins)

    def clear_pins(self, event):
        for field in (self.pin, self.new_pin, self.confirm):
            field.delete(0, "end")

    def register(self):
        try:
            if self.new_pin.get() != self.confirm.get():
                raise ValueError("PINs do not match. Enter both again.")
            number = self.bank.create(self.name.get(), self.new_pin.get(), self.opening.get())
        except (ValueError, sqlite3.Error) as error:
            self.new_pin.delete(0, "end")
            self.confirm.delete(0, "end")
            messagebox.showerror("Account not created", str(error))
            return
        self.welcome(number)

    def sign_in(self):
        try:
            index = self.picker.current()
            if index < 0:
                raise ValueError("Select your account first.")
            pin = self.pin.get()
            self.pin.delete(0, "end")
            self.bank.login(str(self.saved[index][0]), pin)
        except (ValueError, sqlite3.Error) as error:
            messagebox.showerror("Login", str(error))
            return
        self.dashboard()

    def change_pin(self):
        from tkinter.simpledialog import askstring
        values = []
        for prompt in ("Current PIN", "New 4-digit PIN", "Confirm new PIN"):
            value = askstring("Change PIN", prompt, show="*", parent=self.root)
            if value is None:
                return
            values.append(value)
        old, new, repeat = values
        if new != repeat:
            messagebox.showerror("Change PIN", "New PINs do not match.")
            return
        try:
            self.bank.change_pin(old, new)
        except (ValueError, sqlite3.Error) as error:
            if self.bank.current is None:
                self.welcome()
            messagebox.showerror("PIN unchanged", str(error))
            return
        self.welcome()
        messagebox.showinfo("PIN changed", "Log in again with your new PIN.")

    def dashboard(self):
        self.clear()
        top = ttk.Frame(self.body)
        top.pack(fill="x")
        ttk.Button(top, text="Log out", command=self.welcome).pack(side="right")
        ttk.Button(top, text="Change PIN", command=self.change_pin).pack(side="right")
        self.heading = ttk.Label(top, font=("Helvetica", 16, "bold"), wraplength=520)
        self.heading.pack(side="left")
        form = ttk.Frame(self.body)
        form.pack(fill="x", pady=16)
        self.action = ttk.Combobox(form, values=("Deposit", "Withdraw", "Transfer"),
                                   state="readonly", width=12)
        self.action.current(0)
        self.action.pack(side="left", anchor="s")
        amount_box = ttk.Frame(form)
        amount_box.pack(side="left", padx=8, fill="x")
        self.amount = self.field(amount_box, "Amount (₹)")
        self.amount.configure(width=14)
        recipient_box = ttk.Frame(form)
        recipient_box.pack(side="left", padx=8, expand=True, fill="x")
        ttk.Label(recipient_box, text="Recipient on this computer").pack(anchor="w", pady=(12, 4))
        self.target = ttk.Combobox(recipient_box, state="disabled", width=26,
                                   postcommand=self.load_recipients)
        self.target.pack(fill="x")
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
        self.target.set("")
        self.recipients = {}
        self.target.configure(state="disabled", values=())
        if self.action.get() == "Transfer":
            self.target.configure(state="readonly")
            self.load_recipients()

    def load_recipients(self):
        self.recipients = {f"#{number}  •  {name}": str(number)
                           for number, name in self.bank.accounts()
                           if number != self.bank.current}
        self.target.configure(values=list(self.recipients))
        if self.target.get() not in self.recipients:
            self.target.set("Choose recipient…" if self.recipients else "No other accounts yet")

    def refresh(self):
        name, balance = self.bank.summary()
        self.heading.configure(text=f"{name}  •  #{self.bank.current}  |  {money(balance)}")
        self.rows.delete(*self.rows.get_children())
        for date, detail, change, after in self.bank.history(5 if self.mini.get() else -1):
            self.rows.insert("", "end", values=(date, detail, money(change), money(after)))

    def submit(self):
        action, value = self.action.get(), self.amount.get()
        target = destination = ""
        if action == "Transfer":
            self.load_recipients()
            label = self.target.get()
            if not self.recipients:
                messagebox.showinfo("No recipients", "Log out and create a second practice account on this computer.")
                return
            if label not in self.recipients:
                messagebox.showinfo("Choose recipient", "Select a recipient from the list first.")
                return
            target = self.recipients[label]
            destination = f" to {label}"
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

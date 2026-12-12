"""Single-user, local banking simulator. All amounts are integer paise."""
import hashlib
import hmac
import re
import secrets
import sqlite3
import time
from pathlib import Path

DATABASE = Path.home() / ".bhanu-bank" / "accounts.sqlite3"
LIMIT = 99_999_999_999


def parse_amount(text):
    match = re.fullmatch(r"([0-9]{1,9})(?:\.([0-9]{1,2}))?", text.strip())
    if not match:
        raise ValueError("Enter a positive amount like 500 or 25.50 (up to 9 whole digits).")
    value = int(match[1]) * 100 + int((match[2] or "").ljust(2, "0"))
    if not value:
        raise ValueError("Amount must be greater than zero.")
    return value


def money(value):
    whole, fraction = divmod(abs(value), 100)
    return f"{'-' if value < 0 else ''}₹{whole:,}.{fraction:02d}"


def pin_hash(pin, salt):
    return hashlib.pbkdf2_hmac("sha256", pin.encode(), salt, 600_000)


def account_number(text):
    if not re.fullmatch(r"[1-9][0-9]{0,17}", text.strip()):
        raise ValueError("Enter a valid account number.")
    return int(text)


class Bank:
    def __init__(self, path=DATABASE):
        if path == DATABASE:
            DATABASE.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.execute("PRAGMA foreign_keys = ON")
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS accounts (
                id INTEGER PRIMARY KEY, name TEXT NOT NULL,
                salt BLOB NOT NULL, digest BLOB NOT NULL,
                balance INTEGER NOT NULL DEFAULT 0 CHECK(balance BETWEEN 0 AND 99999999999),
                failures INTEGER NOT NULL DEFAULT 0, retry_at INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS entries (
                id INTEGER PRIMARY KEY, account INTEGER NOT NULL REFERENCES accounts,
                created TEXT DEFAULT CURRENT_TIMESTAMP, description TEXT NOT NULL,
                change INTEGER NOT NULL, balance INTEGER NOT NULL
            );
            CREATE INDEX IF NOT EXISTS history ON entries(account, id);
        """)
        self.current = None

    def accounts(self):
        """Local simulator picker. Never expose balances or PIN data here."""
        return self.db.execute("SELECT id,name FROM accounts ORDER BY id DESC").fetchall()

    def create(self, name, pin, opening=""):
        amount = parse_amount(opening) if opening.strip() else 0
        name = name.strip()
        if not name or len(name) > 50 or not name.isprintable():
            raise ValueError("Enter a name between 1 and 50 printable characters.")
        if not re.fullmatch("[0-9]{4}", pin):
            raise ValueError("PIN must contain exactly four digits.")
        salt = secrets.token_bytes(16)
        with self.db:
            number = self.db.execute(
                "INSERT INTO accounts(name,salt,digest) VALUES(?,?,?)",
                (name, salt, pin_hash(pin, salt))
            ).lastrowid
            if amount:
                self._post(number, amount, "Opening deposit")
            return number

    def logout(self):
        self.current = None

    def login(self, number, pin):
        self.logout()
        number = account_number(number)
        if not re.fullmatch("[0-9]{4}", pin):
            raise ValueError("Enter exactly four digits, including any leading zero.")
        row = self.db.execute(
            "SELECT salt,digest,failures,retry_at FROM accounts WHERE id=?", (number,)
        ).fetchone()
        now = int(time.time())
        if not row:
            raise ValueError("Account not found on this computer.")
        salt, digest, failures, retry_at = row
        if now < retry_at:
            raise ValueError(f"Try again in {retry_at - now} seconds.")
        valid = hmac.compare_digest(
            pin_hash(pin, salt), digest
        )
        attempts = 0 if valid else failures + 1
        locked = attempts >= 3
        with self.db:
            self.db.execute("UPDATE accounts SET failures=?,retry_at=? WHERE id=?",
                            (0 if locked else attempts, now + 30 if locked else 0, number))
        if locked:
            raise ValueError("Three failed attempts. Try again in 30 seconds.")
        if not valid:
            raise ValueError(f"Incorrect PIN for account #{number}. Check the selected account.")
        self.current = number

    def change_pin(self, current_pin, new_pin):
        self.summary()
        if not re.fullmatch("[0-9]{4}", new_pin) or current_pin == new_pin:
            raise ValueError("Choose a different four-digit PIN.")
        self.login(str(self.current), current_pin)
        salt = secrets.token_bytes(16)
        with self.db:
            self.db.execute("UPDATE accounts SET salt=?,digest=? WHERE id=?",
                            (salt, pin_hash(new_pin, salt), self.current))
        self.logout()

    def summary(self):
        if self.current is None:
            raise ValueError("Log in first.")
        return self.db.execute("SELECT name,balance FROM accounts WHERE id=?",
                               (self.current,)).fetchone()

    def history(self, limit=-1):
        self.summary()
        return self.db.execute("""
            SELECT datetime(created,'localtime'),description,change,balance
            FROM entries WHERE account=? ORDER BY id DESC LIMIT ?
        """, (self.current, limit)).fetchall()

    def _post(self, number, change, description):
        row = self.db.execute("SELECT balance FROM accounts WHERE id=?", (number,)).fetchone()
        if not row:
            raise ValueError("Recipient account does not exist.")
        balance = row[0] + change
        if balance < 0:
            raise ValueError("Insufficient balance.")
        if balance > LIMIT:
            raise ValueError("Account balance limit exceeded.")
        self.db.execute("UPDATE accounts SET balance=? WHERE id=?", (balance, number))
        self.db.execute(
            "INSERT INTO entries(account,description,change,balance) VALUES(?,?,?,?)",
            (number, description, change, balance)
        )

    def transact(self, action, amount, recipient=""):
        self.summary()
        value = parse_amount(amount)
        # Acquire the write lock before reading balances. Both transfer entries
        # commit together, or SQLite rolls back the entire operation.
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            if action == "Deposit":
                self._post(self.current, value, action)
            elif action == "Withdraw":
                self._post(self.current, -value, action)
            elif action == "Transfer":
                target = account_number(recipient)
                if target == self.current:
                    raise ValueError("Choose another account.")
                self._post(self.current, -value, f"Sent to #{target}")
                self._post(target, value, f"Received from #{self.current}")
            else:
                raise ValueError("Unknown transaction.")

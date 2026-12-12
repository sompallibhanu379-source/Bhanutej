import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from bank import Bank, parse_amount
from Bhanu import console


class BankingTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "test.db"
        self.b = Bank(self.path)
        self.addCleanup(self.b.db.close)
        self.id = str(self.b.create("Bhanu", "6789"))
        self.b.login(self.id, "6789")

    def test_original_example_and_restart(self):
        for action, amount in [("Deposit", "1000"), ("Deposit", "500"), ("Withdraw", "200")]:
            self.b.transact(action, amount)
        self.b.db.close()
        other = Bank(self.path)
        self.addCleanup(other.db.close)
        other.login(self.id, "6789")
        self.assertEqual(other.summary(), ("Bhanu", 130000))
        self.assertEqual([r[2] for r in other.history()], [-20000, 50000, 100000])

    def test_no_access_after_wrong_pin(self):
        with self.assertRaises(ValueError):
            self.b.login(self.id, "1234")
        for operation in (self.b.history, self.b.summary, lambda: self.b.transact("Deposit", "10")):
            with self.assertRaises(ValueError):
                operation()

    def test_lockout(self):
        with patch("bank.time.time", return_value=100):
            for pin in ("1111", "2222", "3333", "6789"):
                with self.assertRaises(ValueError):
                    self.b.login(self.id, pin)
        with patch("bank.time.time", return_value=131):
            self.b.login(self.id, "6789")

    def test_invalid_input(self):
        for name, pin in [("", "1234"), ("A", "123"), ("B", "abcd")]:
            with self.assertRaises(ValueError):
                self.b.create(name, pin)
        for bad in ["-200", "0", "abc", "NaN", "inf", "1.001", "", "1e6"]:
            with self.assertRaises(ValueError):
                parse_amount(bad)
        with self.assertRaises(ValueError):
            self.b.transact("Withdraw", "1")
        self.assertEqual(self.b.history(), [])

    def test_transfer_and_rollback(self):
        second = str(self.b.create("Sai", "0123"))
        self.b.transact("Deposit", "50")
        for bad in [self.id, "999", "", "abc"]:
            with self.assertRaises(ValueError):
                self.b.transact("Transfer", "10", bad)
        self.b.transact("Transfer", "10.01", second)
        self.assertEqual(self.b.summary()[1], 3999)
        self.assertEqual(len(self.b.history()), 2)
        self.b.login(second, "0123")
        self.assertEqual(self.b.summary(), ("Sai", 1001))
        self.assertEqual(len(self.b.history()), 1)

    def test_statement(self):
        for _ in range(7):
            self.b.transact("Deposit", "0.10")
        self.assertEqual(len(self.b.history(5)), 5)
        self.assertEqual(self.b.summary()[1], 70)

    def test_menu(self):
        self.b.logout()
        steps = ["1", "Demo", "2", "2", "1", "oops", "1", "50", "2", "5", "4", "5", "6", "7", "0"]
        output = io.StringIO()
        with patch("builtins.input", side_effect=steps), patch("Bhanu.getpass", return_value="0123"):
            with redirect_stdout(output):
                console(self.b)
        self.assertIn("Demo  •  Account #2  •  Balance ₹45.00", output.getvalue())
        self.assertIsNone(self.b.current)

    @unittest.skipUnless(sys.platform in ("darwin", "win32") or os.environ.get("DISPLAY"), "requires a graphical display")
    def test_desktop(self):
        import tkinter as tk
        from desktop import Desktop
        root = tk.Tk()
        self.addCleanup(root.destroy)
        app = Desktop(root, self.b)
        self.b.login(self.id, "6789")
        app.dashboard()
        app.amount.insert(0, "500")
        with patch("desktop.messagebox.askyesno", return_value=True):
            app.submit()
        root.update()
        self.assertEqual(len(app.rows.get_children()), 1)
        self.assertIn("₹500.00", app.heading.cget("text"))
        app.welcome()
        self.assertIsNone(self.b.current)

    def test_creation_and_pin_update(self):
        with self.assertRaises(ValueError):
            self.b.create("Demo", "0123", "-100")
        self.assertEqual(len(self.b.accounts()), 1)
        number = str(self.b.create("Demo", "0123", "100.05"))
        self.b.login(number, "0123")
        self.assertEqual(self.b.history()[0][2:], (10005, 10005))
        with self.assertRaises(ValueError):
            self.b.change_pin("9999", "0124")
        self.assertIsNone(self.b.current)
        self.b.login(number, "0123")
        self.b.change_pin("0123", "0124")
        self.assertIsNone(self.b.current)
        with self.assertRaises(ValueError):
            self.b.login(number, "0123")
        self.b.login(number, "0124")
        self.assertEqual(self.b.summary(), ("Demo", 10005))

    @unittest.skipUnless(sys.platform in ("darwin", "win32") or os.environ.get("DISPLAY"),
                         "requires a graphical display")
    def test_three_desktop_accounts(self):
        import tkinter as tk
        from desktop import Desktop
        root = tk.Tk()
        self.addCleanup(root.destroy)
        app = Desktop(root, self.b)
        examples = [("Demo", "0012"), ("Demo", "3322"), ("Third", "5555")]
        with patch("desktop.messagebox.showerror") as error:
            for number, (name, pin) in enumerate(examples, 2):
                app.tabs.select(1)
                root.update()
                app.name.insert(0, name)
                app.new_pin.insert(0, pin)
                app.confirm.insert(0, pin)
                app.create_button.invoke()
                root.update()
                self.assertEqual(app.saved[app.picker.current()][0], number)
                app.pin.insert(0, pin)
                app.login_button.invoke()
                root.update()
                self.assertEqual(self.b.current, number)
                app.welcome()
            error.assert_not_called()
            self.b.db.close()
            reopened = Bank(self.path)
            self.addCleanup(reopened.db.close)
            app.bank = reopened
            for number, (name, pin) in enumerate(examples, 2):
                app.welcome()
                root.update()
                app.picker.current(app.saved.index((number, name)))
                app.pin.insert(0, pin)
                app.login_button.invoke()
                self.assertEqual(reopened.current, number)
            error.assert_not_called()

    @unittest.skipUnless(sys.platform in ("darwin", "win32") or os.environ.get("DISPLAY"),
                         "requires a graphical display")
    def test_recipient_picker(self):
        import tkinter as tk
        from desktop import Desktop
        root = tk.Tk()
        self.addCleanup(root.destroy)
        app = Desktop(root, self.b)
        self.b.login(self.id, "6789")
        self.b.transact("Deposit", "100")
        app.dashboard()
        app.action.set("Transfer")
        app.action.event_generate("<<ComboboxSelected>>")
        root.update()
        app.amount.insert(0, "25")
        with patch("desktop.messagebox.showinfo") as info, patch("desktop.messagebox.askyesno") as ask:
            app.submit()
            self.assertEqual(info.call_args.args[0], "No recipients")
            first = self.b.create("Sai", "0123")
            second = self.b.create("Sai", "4567")
            app.submit()
            self.assertEqual(info.call_args.args[0], "Choose recipient")
            ask.assert_not_called()
            self.assertTrue(app.target.instate(["readonly"]))
            self.assertEqual(list(app.recipients.values()), [str(second), str(first)])
            app.target.current(1)
            ask.return_value = False
            app.submit()
            self.assertEqual(self.b.summary()[1], 10000)
            self.assertIn(f"#{first}  •  Sai", ask.call_args.args[1])
            ask.return_value = True
            app.submit()
            self.assertEqual(self.b.summary()[1], 7500)
            self.assertEqual(app.target.current(), -1)
            self.b.login(str(first), "0123")
            self.assertEqual(self.b.summary()[1], 2500)
            self.b.login(str(second), "4567")
            self.assertEqual(self.b.summary()[1], 0)

"""Run with python3 Bhanu.py or python3 Bhanu.py --gui."""
import argparse
from getpass import getpass
import sqlite3

from bank import Bank, money


def console(bank):
    print("Bhanu Bank | Local practice accounts only. Use a fictional PIN.")
    while True:
        try:
            if bank.current is None:
                choice = input("\n1 Create account   2 Login   0 Exit\n> ").strip()
                if choice == "0":
                    return
                if choice == "1":
                    number = bank.create(input("Name: "), getpass("New 4-digit PIN: "))
                    print(f"Account #{number} created. Save this number to log in.")
                elif choice == "2":
                    bank.login(input("Account number: "), getpass("PIN: "))
                else:
                    print("Choose 1, 2 or 0.")
                continue

            name, balance = bank.summary()
            print(f"\n{name}  •  Account #{bank.current}  •  Balance {money(balance)}")
            choice = input("1 Deposit   2 Withdraw   3 Transfer   4 Balance\n"
                           "5 History   6 Mini statement   7 Logout   0 Exit\n> ").strip()
            if choice == "0":
                return
            if choice == "7":
                bank.logout()
            elif choice in ("1", "2", "3"):
                action = {"1": "Deposit", "2": "Withdraw", "3": "Transfer"}[choice]
                target = input("Recipient account number: ") if choice == "3" else ""
                bank.transact(action, input("Amount in rupees: "), target)
                print(f"{action} successful.")
            elif choice in ("5", "6"):
                print("Mini statement (last 5)" if choice == "6" else "Full history")
                rows = bank.history(5 if choice == "6" else -1)
                if not rows:
                    print("No transactions yet.")
                for date, detail, change, after in rows:
                    print(f"{date} | {detail} | {money(change)} | Balance {money(after)}")
            elif choice != "4":
                print("Choose a listed option.")
        except (ValueError, sqlite3.Error) as error:
            print(error)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gui", action="store_true", help="Open the desktop app")
    args = parser.parse_args()
    bank = Bank()
    try:
        if args.gui:
            try:
                import tkinter as tk
                from desktop import Desktop
            except ImportError:
                parser.error("Tkinter unavailable. Run python3 Bhanu.py for terminal mode.")
            try:
                root = tk.Tk()
            except tk.TclError:
                parser.error("No desktop display. Run python3 Bhanu.py for terminal mode.")
            Desktop(root, bank)
            root.mainloop()
        else:
            console(bank)
    except (EOFError, KeyboardInterrupt):
        print("\nGoodbye.")
    finally:
        bank.db.close()


if __name__ == "__main__":
    main()

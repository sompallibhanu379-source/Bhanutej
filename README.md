# Bhanu Bank

A Python banking simulator for practising account management, input validation and SQLite transactions. Use the terminal or the Tkinter desktop app. Both interfaces share the same local accounts.

**For learning only.** Use fictional names and practice PINs. This project handles no real money. A four-digit PIN and a local database are unsuitable for real banking.

## Run on macOS

Install Python 3.10 or newer. In Terminal, download the project once and open its folder.

```sh
git clone https://github.com/sompallibhanu379-source/Bhanutej.git
cd Bhanutej
python3 Bhanu.py --gui
```

If you already have the project, open its folder in Cursor and run the last command in the integrated terminal. The desktop view requires Tkinter. To check that Tkinter opens a window, run `python3 -m tkinter`.

For the terminal menu, run the following command. PIN typing is hidden in an interactive terminal.

```sh
python3 Bhanu.py
```

No pip packages are required.

## Update an existing Mac installation

Close the old window. In the existing Bhanutej repository folder run the following commands.

```sh
git pull --ff-only
python3 Bhanu.py --gui
```

The desktop login tab lists local practice accounts by number and name. Pick the matching number if names repeat. Enter the original four digits, including any leading zero. If no accounts appear, check that you are using the same Mac and macOS user as before. Refresh the list after creating an account in another window.

The Create account tab asks for the PIN twice and accepts an optional positive opening deposit. The new account is selected automatically. Use Change PIN after login to replace a known PIN. Anyone using the same macOS profile can see the account list. Balances and history are shown in the app only after login.

## Try a complete example

1. Create an account for Bhanu, choose a four-digit practice PIN and save the account number. Leave the opening deposit blank.
2. Log in with that number and PIN. The opening balance is ₹0.00.
3. Deposit ₹1,000, deposit ₹500 and withdraw ₹200. Enter amounts as plain numbers like `1000` or `25.50`.
4. Check the balance of **₹1,300.00**. The mini statement shows up to five recent entries, newest first. Full history shows all entries.
5. Log out and create a second account. Log back into the first account and choose **Transfer**. In the desktop app, select the second account from the recipient list, enter 100 and click **Continue**. Check the name and number before confirming. Only other accounts saved on this computer appear. In terminal mode, type the recipient number when prompted. The balances should be ₹1,200 and ₹100.
6. Close and reopen the program. Log in again to check that the balance and history were saved.

## How it works

- `Bhanu.py` runs the terminal menu and launches the optional desktop view in `desktop.py`.
- `bank.py` stores amounts as integer paise. Deposits, withdrawals and transfers update balances and history in one SQLite transaction. A failed transfer rolls back both changes.
- Each account has a unique number and a salted PBKDF2 PIN hash. Three failed PIN attempts trigger a 30-second pause.
- Data stays on this computer in `~/.bhanu-bank/accounts.sqlite3`. Names, balances and activity are stored in plain text. The database is outside the repository. Keep it private.
- There is no PIN recovery or online sync. Logging out ends access in the app.

## Tests

Run `python3 -m unittest -v` from the project folder. Tests use temporary databases. The desktop test needs a display and runs under Xvfb on Linux with `xvfb-run -a python3 -m unittest -v`.

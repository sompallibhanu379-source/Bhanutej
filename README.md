# Bhanu Bank • Web V2

Bhanu Bank is a browser-based banking simulator for practising transfers between fictional accounts. **V2 is the main project.** The hosted deployment is private. Access to the GitHub repository does not give access to the hosted app.

## Try the web version

1. Open the private site with an authorized browser and select **Create account**. Use a fictional name, a unique username and an original practice password. Enter 1000 as the opening balance.
2. Sign out and create a second practice account with a zero balance, or use a separate authorized browser session.
3. Sign in to the first account, choose **Transfer**, select the recipient by name and username, and send ₹250.
4. Review the details, confirm once and open the receipt. Refresh the second account to see the credit. The two balances should be ₹750 and ₹250.
5. Use search and filters to find payments. Print the filtered statement or a single receipt and choose **Save as PDF** in your browser.

## How V2 works

The [web project](web/) uses a JavaScript Worker and a shared D1 database. One ledger entry records both sides of a transfer. The app checks available funds in the same SQL statement, stores integer paise and rejects duplicate submissions using a transaction ID. Browser sessions use expiring cookies. A visible dashboard refreshes automatically about every 12 seconds when no dialog is open.

The simulator lists practice usernames and display names for recipient selection. Use fictional information only. Never use a real banking password or enter financial details. No real funds, external payments or automatic migration from desktop accounts are supported.

## Development

With Node.js 24 installed, run the following commands from the repository root.

```sh
cd web
npm test
npm run build
npm run validate
```

See [the web guide](web/README.md) for deployment details.

---

# V1 • Desktop and terminal edition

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

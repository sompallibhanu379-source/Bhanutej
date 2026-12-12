# Bhanu Bank V2

Responsive practice banking for a shared, private simulator. No real financial accounts, money or payment integrations. Display names and usernames are visible to other participants. Use fictional details and unique practice passwords. Desktop databases are separate.

The Worker serves the interface and JSON API from one origin. Bind a D1 database as DB and apply drizzle/0000_bank.sql before first use. Each movement is one ledger row. The conditional insert checks available funds within the same SQL statement. Amounts are integer paise. Sessions expire after 24 hours.

Run `npm test` on Node 24 to exercise independent cookie sessions using the SQLite adapter. Run `npm run build` and `npm run validate` to check the deployment bundle. The host supplies the project-specific hosting manifest. No dependencies are required.

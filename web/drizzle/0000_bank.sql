CREATE TABLE people (handle TEXT PRIMARY KEY, name TEXT NOT NULL, salt TEXT NOT NULL, digest TEXT NOT NULL, failures INTEGER DEFAULT 0, retry INTEGER DEFAULT 0);
--> statement-breakpoint
CREATE TABLE sessions (token TEXT PRIMARY KEY, owner TEXT NOT NULL REFERENCES people(handle), expires INTEGER NOT NULL);
--> statement-breakpoint
CREATE TABLE ledger (id TEXT PRIMARY KEY, sender TEXT REFERENCES people(handle), recipient TEXT REFERENCES people(handle), amount INTEGER NOT NULL CHECK(amount BETWEEN 1 AND 100000000), note TEXT NOT NULL, stamp INTEGER NOT NULL, CHECK(sender IS NOT recipient));
--> statement-breakpoint
CREATE INDEX outgoing ON ledger(sender);
--> statement-breakpoint
CREATE INDEX incoming ON ledger(recipient);

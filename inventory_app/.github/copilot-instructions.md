## Quick orientation

This repository is a small, single-user desktop inventory app written in Python (Tkinter GUI + CLI). Key files:

- `inventory.py` - core Inventory class. Stores data as JSON (shape: `{ "products": { "<sku>": { "name": str, "qty": int, "min_qty": int } } }`). Uses a threading.Lock and atomic read/write helpers.
- `gui.py` - Tkinter application using `Inventory`. UI reads/writes `data/storage.json` (default persisted under %APPDATA%/InventoryApp/storage.json when launched via GUI). Highlights low-stock rows with a `low` tag.
- `main.py` - CLI wrapper around `Inventory` for scripted usage. Commands: `list`, `add`, `remove`, `in`, `out`, `alert`.
- `auth.py` - currently empty; placeholder for authentication/authorization logic.
- `data/storage.json` - example storage file (starts as `{ "products": {} }`).
- `tests/test_inventory.py` - unit tests for `Inventory` (add/get, entries/exits, low stock).

## Big-picture architecture

- Single-process, single-file JSON persistence. No server or network layer exists today.
- GUI and CLI both depend on the same `Inventory` class; they share the same storage format and are the primary integration points.
- Installer tooling is present (`build_installer.ps1`, Inno/WiX artifacts) — packaging is Windows-centric.

Why this matters for contributors and agents

- Changes to storage shape (e.g., adding users, logs, SKU generation metadata) must be backward-compatible with `inventory.py` read/write to avoid breaking both GUI and CLI.
- Adding networked auth or remote sync will require introducing a service boundary (a small local REST API or remote backend) or migrating to a multi-process architecture.

## Developer workflows & commands

- Run CLI commands from repository root:

  - List products: `python main.py list`
  - Add product: `python main.py add SKU "Name" 10 --min 2`
  - Low-stock alert: `python main.py alert`

- Run GUI: `python gui.py` (the GUI chooses a storage path under `%APPDATA%/InventoryApp/storage.json` by default).

- Run tests: `python -m unittest discover -v` from the repository root.

- Build installer (Windows PowerShell): run `.uild_installer.ps1` (requires Inno Setup / WiX for full artifacts). See `README.md` for details.

## Project-specific patterns and conventions

- Storage is a single JSON file. All writes go through `Inventory._write()` which overwrites the file. Use `LOCK` for concurrency safety when adding new features that touch storage.
- SKU is currently provided manually by the user. `gui.py` will use Treeview item ids as SKUs (iid==sku).
- Low-stock logic: `Inventory.low_stock()` returns items where `qty <= min_qty`. The GUI marks these rows with a `low` tag and shows a warning dialog in `show_alerts()`.

## Integration points to update for requested features

The user asked for: Internet connectivity + login system (admin-managed users), automatic SKU generation, low-stock "to-buy" list, and access/action logs. Suggested minimal, low-risk approach:

1. Add an on-disk `users` section in the same JSON storage file for local auth and a simple admin password (hashed). Example shape extension:

```json
{
  "products": { ... },
  "users": {
    "admin": { "password_hash": "<bcrypt>", "role": "admin" }
  },
  "logs": [ {"ts": "ISO8601", "user": "admin", "action": "add_product", "sku": "sku1", "meta": {...}} ],
  "next_sku": 1000
}
```

2. Implement `auth.py` to support:
   - Password hashing using `bcrypt` or `hashlib.pbkdf2_hmac` (repo currently doesn't list bcrypt; update `requirements.txt` if using it).
   - Functions: `init_admin(password)`, `verify_user(username, password)`, `create_user(admin_user, username, password)`, `log_action(user, action, meta)`.

3. Auto-SKU: `Inventory.add_product()` can accept `sku=None` and generate one using `data["next_sku"]` (increment post-write) to avoid collisions. Use a simple numeric scheme (e.g., `MAT-0001001`) stored in `next_sku`.

4. Low-stock "to-buy" list: `Inventory.to_buy()` returns products where `qty <= min_qty` and can optionally export a CSV or persist a `to_buy` list into `data/buy_list.json` for later processing.

5. Logging: Append a concise action log entry on every mutating operation (add/remove/entries/exits/login). Keep logs as an append-only array in the same `storage.json` (beware of growth; rotate or export when > 10000 entries).

6. Internet & multi-user access (non-breaking incremental path):
   - Minimal: add an optional remote sync/auth mode later. To keep the app usable offline, implement local auth first and a small REST shim only if the user wants centralized access.
   - If the user requires multiple remote users simultaneously accessing the same inventory, recommend either:
     - Running a small Flask/FastAPI service that reads/writes the storage and exposes endpoints (requires migration from file-locking to DB or single-server file locking), or
     - Migrating storage to SQLite (single-file but safe for multiple connections) before adding a network API.

## Examples from code

- Inventory read/write pattern (use LOCK and call `_write()` to persist changes): `inventory.py`.
- GUI search and low-stock tagging: `gui.py` (see `refresh_list()` and `tag_configure('low', ...)`).
- CLI entry points and default storage path: `main.py` (uses `data/storage.json` unless `--storage` passed).

## Safety notes for agents

- Don't change the top-level storage file shape without providing a migration path (read old format and extend). Both CLI and GUI expect `products` as the root key.
- New dependencies must be added to `requirements.txt`. Keep Windows packaging in mind (packagers expect pure-Python or included wheels).

## Short actionable TODOs for the next implementation step

1. Implement `auth.py` with local admin creation and password verification. (File: `auth.py`)
2. Extend `inventory.py` storage shape to include `users`, `logs`, and `next_sku`. Make `add_product()` accept `sku=None` to auto-generate.
3. Add logging hooks to mutating methods (`add_product`, `remove_product`, `entries`, `exits`) calling `log_action()`.
4. Add `to_buy()` method to `Inventory` and a CLI command `buylist` in `main.py` and a button in `gui.py` to export.

If you'd like, I can implement the first two items now (local auth + auto-SKU + basic logging) and run tests. Tell me if you prefer local-only auth or an online central auth server.

---
Please review this draft and tell me what to clarify or what implementation you'd like me to start with next.

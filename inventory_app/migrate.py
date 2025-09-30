import json
from pathlib import Path
from inventory_app.db import init_db, SessionLocal, Product, User, LogEntry


from typing import Optional


def migrate(json_path: str, db_path: Optional[str] = None) -> None:
    p = Path(json_path)
    if not p.exists():
        raise FileNotFoundError(json_path)
    data = json.loads(p.read_text(encoding="utf-8"))
    init_db()
    with SessionLocal() as session:
        products = data.get("products", {})
        for sku, pinfo in products.items():
            pr = Product(
                sku=sku,
                name=pinfo.get("name"),
                qty=int(pinfo.get("qty", 0)),
                min_qty=int(pinfo.get("min_qty", 1)),
            )
            session.add(pr)
        users = data.get("users", {})
        for uname, uinfo in users.items():
            u = User(
                username=uname,
                password_hash=uinfo.get("password_hash", ""),
                role=uinfo.get("role", "user"),
            )
            session.add(u)
        logs = data.get("logs", [])
        for log in logs:
            le = LogEntry(
                user=log.get("user"), action=log.get("action"), meta=log.get("meta")
            )
            session.add(le)
        session.commit()


if __name__ == "__main__":
    import sys

    json_path = sys.argv[1] if len(sys.argv) > 1 else "data/storage.json"
    migrate(json_path)
    print("Migration completa")

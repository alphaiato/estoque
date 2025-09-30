import json
from pathlib import Path
from typing import Optional, Dict, Any
from datetime import datetime

# Import the same lock used by Inventory to avoid races on the storage file
from .inventory import LOCK

from passlib.hash import pbkdf2_sha256

LOG_ROTATE_THRESHOLD = 10000


def get_user_role(username: str, storage_path: str) -> Optional[str]:
    from typing import Dict, Any

    data: Dict[str, Any] = _read(storage_path)
    users = data.get("users", {})
    u = users.get(username)
    if not u:
        return None
    return u.get("role")


def export_logs(storage_path: str, dest: Optional[str] = None) -> str:
    """Export current logs to a file. Returns path of exported file."""
    from typing import Dict, Any

    data: Dict[str, Any] = _read(storage_path)
    logs = data.get("logs", [])
    p = Path(storage_path)
    logs_dir = p.parent / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")
    dest_path = Path(dest) if dest else logs_dir / f"logs-{ts}.json"
    with open(dest_path, "w", encoding="utf-8") as f:
        json.dump(logs, f, ensure_ascii=False, indent=2)
    return str(dest_path)


def _read(storage_path: str) -> Dict[str, Any]:
    p = Path(storage_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    if not p.exists():
        # minimal structure
        from typing import Dict, Any

        data: Dict[str, Any] = {"products": {}}
        with LOCK:
            with open(p, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        return data
    with LOCK:
        with open(p, "r", encoding="utf-8") as f:
            return json.load(f)


def _write(storage_path: str, data: Dict[str, Any]) -> None:
    p = Path(storage_path)
    with LOCK:
        with open(p, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)


def init_admin(password: str, storage_path: str) -> None:
    """Create or overwrite the admin user with the provided password."""
    data = _read(storage_path)
    users = data.get("users") or {}
    users["admin"] = {"password_hash": pbkdf2_sha256.hash(password), "role": "admin"}
    data["users"] = users
    # ensure logs and next_sku exist
    if "logs" not in data:
        data["logs"] = []
    if "next_sku" not in data:
        data["next_sku"] = 1000
    _write(storage_path, data)
    log_action("admin", "init_admin", {"note": "admin initialized"}, storage_path)


def verify_user(username: str, password: str, storage_path: str) -> bool:
    data = _read(storage_path)
    users = data.get("users", {})
    u = users.get(username)
    if not u:
        return False
    try:
        return pbkdf2_sha256.verify(password, u.get("password_hash", ""))
    except Exception:
        return False


def create_user(
    admin_user: str,
    admin_password: str,
    username: str,
    password: str,
    storage_path: str,
) -> bool:
    """Create a new user; only allowed if admin_user is validated and has role 'admin'. Returns True on success."""
    data = _read(storage_path)
    users = data.get("users", {})
    admin = users.get(admin_user)
    if not admin:
        return False
    # verify admin credentials
    try:
        ok = pbkdf2_sha256.verify(admin_password, admin.get("password_hash", ""))
    except Exception:
        return False
    if not ok or admin.get("role") != "admin":
        return False
    # create user
    users[username] = {"password_hash": pbkdf2_sha256.hash(password), "role": "user"}
    data["users"] = users
    _write(storage_path, data)
    log_action(admin_user, "create_user", {"created": username}, storage_path)
    return True


def log_action(
    user: str, action: str, meta: Optional[Dict[str, Any]], storage_path: str
) -> None:
    data = _read(storage_path)
    logs = data.get("logs") or []
    entry = {
        "ts": datetime.utcnow().isoformat() + "Z",
        "user": user,
        "action": action,
        "meta": meta or {},
    }
    logs.append(entry)
    data["logs"] = logs
    _write(storage_path, data)

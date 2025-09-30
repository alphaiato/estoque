import json
import threading
from typing import Dict, Optional, Any, Union
import types
from pathlib import Path

LOCK = threading.Lock()


class Inventory:
    """Simple inventory that persists to a JSON file.

    Data format:
      {"products": {"sku": {"name": str, "qty": int, "min_qty": int}}}

    """

    def __init__(self, storage_path: Union[str, Path]):
        self.storage_path = Path(storage_path)
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        if not self.storage_path.exists():
            # initialize extended schema with products, users, logs, next_sku
            self._write({"products": {}, "users": {}, "logs": [], "next_sku": 1000})
        self._data = self._read()
        # optional: import auth module for logging if available
        try:
            import auth as _auth

            self._auth = _auth
        except Exception:
            self._auth = None
        # try to use DB-backed repository if available; fall back to file storage
        # Only use the DB-backed repository when the storage is NOT a JSON file.
        # This preserves legacy behavior for tests and users that explicitly
        # pass a JSON file path for local file storage.
        self._repo: Optional[types.ModuleType] = None
        try:
            # if the storage file looks like a JSON file, keep using file backend
            if self.storage_path.suffix.lower() != ".json":
                from inventory_app import repository as _repo

                self._repo = _repo
            else:
                self._repo = None
        except Exception:
            self._repo = None

    def _read(self) -> Dict[str, Any]:
        with LOCK:
            with open(self.storage_path, "r", encoding="utf-8") as f:
                return json.load(f)

    def _write(self, data: Dict[str, Any]):
        with LOCK:
            with open(self.storage_path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        self._data = data

    def list_products(self) -> Dict[str, Dict[str, Any]]:
        if self._repo:
            prods = self._repo.get_products()
            return {
                p.sku: {"name": p.name, "qty": p.qty, "min_qty": p.min_qty}
                for p in prods
            }
        return self._data.get("products", {})

    def get(self, sku: str) -> Optional[Dict[str, Any]]:
        if self._repo:
            p = self._repo.get_by_sku(sku)
            if not p:
                return None
            return {"name": p.name, "qty": p.qty, "min_qty": p.min_qty}
        return self.list_products().get(sku)

    def add_product(
        self,
        sku: Optional[str],
        name: str,
        qty: int,
        min_qty: int = 1,
        user: Optional[str] = None,
    ) -> str:
        """Add a product. If sku is None, auto-generate using next_sku. Returns the sku used."""
        # prefer repository when available
        if self._repo:
            # repository.create_product will raise ValueError if SKU exists
            p = self._repo.create_product(name=name, qty=qty, min_qty=min_qty, sku=sku)
            try:
                if self._auth:
                    self._auth.log_action(
                        user or "system",
                        "add_product",
                        {"sku": p.sku, "name": p.name, "qty": p.qty, "min": p.min_qty},
                        str(self.storage_path),
                    )
            except Exception:
                pass
            return p.sku
        products = self.list_products()
        if not sku:
            # generate SKU using next_sku counter
            ns = int(self._data.get("next_sku", 1000))
            sku = f"MAT-{ns:07d}"
            self._data["next_sku"] = ns + 1
        products[sku] = {"name": name, "qty": int(qty), "min_qty": int(min_qty)}
        self._data["products"] = products
        self._write(self._data)
        # log action if auth module available
        try:
            if self._auth:
                self._auth.log_action(
                    user or "system",
                    "add_product",
                    {"sku": sku, "name": name, "qty": qty, "min": min_qty},
                    str(self.storage_path),
                )
        except Exception:
            pass
        return sku

    def remove_product(self, sku: str, user: Optional[str] = None) -> None:
        if self._repo:
            ok = self._repo.delete_product(sku)
            if ok:
                try:
                    if self._auth:
                        self._auth.log_action(
                            user or "system",
                            "remove_product",
                            {"sku": sku},
                            str(self.storage_path),
                        )
                except Exception:
                    pass
            return
        products = self.list_products()
        if sku in products:
            del products[sku]
            self._data["products"] = products
            self._write(self._data)
            try:
                if self._auth:
                    self._auth.log_action(
                        user or "system",
                        "remove_product",
                        {"sku": sku},
                        str(self.storage_path),
                    )
            except Exception:
                pass

    def change_qty(self, sku: str, delta: int, user: Optional[str] = None) -> bool:
        if self._repo:
            p = self._repo.change_qty(sku, delta)
            if not p:
                return False
            try:
                if self._auth:
                    action = "entries" if delta > 0 else "exits"
                    self._auth.log_action(
                        user or "system",
                        action,
                        {"sku": sku, "delta": delta},
                        str(self.storage_path),
                    )
            except Exception:
                pass
            return True
        products = self.list_products()
        if sku not in products:
            return False
        products[sku]["qty"] = max(0, products[sku]["qty"] + int(delta))
        self._data["products"] = products
        self._write(self._data)
        try:
            if self._auth:
                action = "entries" if delta > 0 else "exits"
                self._auth.log_action(
                    user or "system",
                    action,
                    {"sku": sku, "delta": delta},
                    str(self.storage_path),
                )
        except Exception:
            pass
        return True

    def to_buy(self) -> Dict[str, Dict[str, Any]]:
        """Return products that are at or below their min quantity (to-buy list)."""
        if self._repo:
            prods = self._repo.low_stock()
            return {
                p.sku: {"name": p.name, "qty": p.qty, "min_qty": p.min_qty}
                for p in prods
            }
        return self.low_stock()

    def entries(self, sku: str, amount: int, user: Optional[str] = None) -> bool:
        return self.change_qty(sku, abs(int(amount)), user=user)

    def exits(self, sku: str, amount: int, user: Optional[str] = None) -> bool:
        return self.change_qty(sku, -abs(int(amount)), user=user)

    def low_stock(self) -> Dict[str, Dict[str, Any]]:
        return {
            sku: p
            for sku, p in self.list_products().items()
            if p["qty"] <= p.get("min_qty", 1)
        }

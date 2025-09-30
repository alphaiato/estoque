import sys
import os
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
from pathlib import Path
from typing import Optional, Any, Dict
import importlib

try:
    mod = importlib.import_module("inventory_app.inventory")
    InventoryClass = getattr(mod, "Inventory")
except Exception:
    mod = importlib.import_module("inventory")
    InventoryClass = getattr(mod, "Inventory")


def _appdata_storage():
    r"""Return a persistent storage path in %APPDATA%\InventoryApp\storage.json.

    This ensures data survives application updates.
    """
    appdata = os.getenv("APPDATA") or os.getenv("XDG_DATA_HOME") or str(Path.home())
    base = Path(appdata) / "InventoryApp"
    base.mkdir(parents=True, exist_ok=True)
    return base / "storage.json"


STORAGE = _appdata_storage()


class InventoryGUI(tk.Tk):
    def __init__(self, storage_path: str = str(STORAGE)):
        super().__init__()
        self.title("Controle de Estoque")
        self.geometry("800x500")
        self.inv = InventoryClass(str(storage_path))
        self.user = None
        # API token and base URL (populated after login if API is reachable)
        self.token = None
        self.api_base = None
        # prompt login on start
        self._ensure_login(str(storage_path))
        self.create_widgets()
        self.refresh_list()

    def create_widgets(self) -> None:
        frm = ttk.Frame(self)
        frm.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # Menu
        menubar = tk.Menu(self)
        admin_menu = tk.Menu(menubar, tearoff=0)
        admin_menu.add_command(label="Criar admin", command=self._create_admin_via_gui)
        admin_menu.add_command(label="Exportar logs", command=self._export_logs_via_gui)
        menubar.add_cascade(label="Admin", menu=admin_menu)
        self.config(menu=menubar)

        # Left: product list
        left = ttk.Frame(frm)
        left.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.tree = ttk.Treeview(
            left, columns=("sku", "name", "qty", "min"), show="headings"
        )
        self.tree.heading("sku", text="SKU")
        self.tree.heading("name", text="Nome")
        self.tree.heading("qty", text="Quantidade")
        self.tree.heading("min", text="Min")
        self.tree.pack(fill=tk.BOTH, expand=True)
        self.tree.column("sku", width=120)
        self.tree.column("name", width=360)
        self.tree.column("qty", width=80, anchor=tk.CENTER)
        self.tree.column("min", width=60, anchor=tk.CENTER)

        # tag style for low stock
        self.tree.tag_configure("low", background="#ffd6d6")

        # Search bar
        searchfrm = ttk.Frame(left)
        searchfrm.pack(fill=tk.X, pady=(6, 0))
        ttk.Label(searchfrm, text="Pesquisar:").pack(side=tk.LEFT)
        self.search_var = tk.StringVar()
        sbox = ttk.Entry(searchfrm, textvariable=self.search_var)
        sbox.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(6, 0))
        sbox.bind("<KeyRelease>", lambda e: self.refresh_list())

        btns = ttk.Frame(left)
        btns.pack(fill=tk.X)
        ttk.Button(btns, text="Atualizar", command=self.refresh_list).pack(side=tk.LEFT)
        ttk.Button(btns, text="Alerta", command=self.show_alerts).pack(side=tk.LEFT)
        ttk.Button(btns, text="Remover", command=self.remove_selected).pack(
            side=tk.LEFT
        )

        # Right: product form
        right = ttk.Frame(frm, width=300)
        right.pack(side=tk.RIGHT, fill=tk.Y)

        ttk.Label(right, text="SKU").pack(anchor=tk.W)
        self.sku_var = tk.StringVar()
        ttk.Entry(right, textvariable=self.sku_var).pack(fill=tk.X)

        ttk.Label(right, text="Nome").pack(anchor=tk.W)
        self.name_var = tk.StringVar()
        ttk.Entry(right, textvariable=self.name_var).pack(fill=tk.X)

        ttk.Label(right, text="Quantidade").pack(anchor=tk.W)
        self.qty_var = tk.IntVar(value=0)
        ttk.Entry(right, textvariable=self.qty_var).pack(fill=tk.X)

        ttk.Label(right, text="Min (alerta)").pack(anchor=tk.W)
        self.min_var = tk.IntVar(value=1)
        ttk.Entry(right, textvariable=self.min_var).pack(fill=tk.X)

        ttk.Button(right, text="Adicionar/Atualizar", command=self.add_product).pack(
            fill=tk.X, pady=(10, 0)
        )
        ttk.Button(right, text="Entrada (+)", command=lambda: self.change_qty(+1)).pack(
            fill=tk.X, pady=(5, 0)
        )
        ttk.Button(right, text="Saída (-)", command=lambda: self.change_qty(-1)).pack(
            fill=tk.X, pady=(5, 0)
        )

    def refresh_list(self) -> None:
        for row in self.tree.get_children():
            self.tree.delete(row)
        from typing import Dict, Any

        q = self.search_var.get().strip().lower() if hasattr(self, "search_var") else ""
        # prefer API when token exists
        products: Dict[str, Dict[str, Any]] | None = None
        if getattr(self, "token", None):
            code, resp = self._api_request("GET", "/products")
            if code == 200 and isinstance(resp, list):
                # resp is list of ProductIn-like dicts
                products = {
                    str(p.get("sku")): {
                        "name": p.get("name"),
                        "qty": p.get("qty"),
                        "min_qty": p.get("min_qty"),
                    }
                    for p in resp
                }
            else:
                products = None

        if products is None:
            # type: ignore[assignment]
            products = self.inv.list_products()

        for sku, p in products.items():
            sku_str = str(sku)
            if q:
                name_val = str(p.get("name", ""))
                if q not in sku_str.lower() and q not in name_val.lower():
                    continue
            tag = "low" if int(p.get("qty", 0)) <= int(p.get("min_qty", 1)) else ""
            self.tree.insert(
                "",
                tk.END,
                iid=sku_str,
                values=(sku_str, p["name"], p["qty"], p.get("min_qty", 1)),
                tags=(tag,),
            )

    def add_product(self) -> None:
        sku = self.sku_var.get().strip()
        name = self.name_var.get().strip()
        qty = self.qty_var.get()
        minq = self.min_var.get()
        if not sku or not name:
            messagebox.showwarning("Erro", "SKU e Nome são obrigatórios")
            return
        # allow empty SKU to auto-generate
        sku_arg = sku if sku else None
        # Try API first if logged in
        if getattr(self, "token", None):
            body = {"name": name, "qty": int(qty), "min_qty": int(minq)}
            if sku_arg:
                body["sku"] = sku_arg
            code, resp = self._api_request("POST", "/products", json_data=body)
            if code == 200 and isinstance(resp, dict) and resp.get("sku"):
                self.refresh_list()
                messagebox.showinfo(
                    "OK", f"Produto adicionado/atualizado (SKU: {resp.get('sku')})"
                )
                return
            # if permission denied or other error, fall back to local

        new_sku = self.inv.add_product(sku_arg, name, qty, minq, user=self.user)
        self.refresh_list()
        messagebox.showinfo("OK", f"Produto adicionado/atualizado (SKU: {new_sku})")

    def change_qty(self, sign: int) -> None:
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("Erro", "Selecione um produto na lista")
            return
        sku = sel[0]
        amt = simpledialog.askinteger(
            "Quantidade", "Informe a quantidade:", parent=self
        )
        if amt is None:
            return
        # prefer API when logged in
        if getattr(self, "token", None):
            delta = amt if sign > 0 else -amt
            code, resp = self._api_request(
                "PATCH", f"/products/{sku}/qty", json_data={"delta": int(delta)}
            )
            if code == 200:
                self.refresh_list()
                return
            # else fall back

        if sign > 0:
            self.inv.entries(sku, amt, user=self.user)
        else:
            self.inv.exits(sku, amt, user=self.user)
        self.refresh_list()

    def remove_selected(self) -> None:
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("Erro", "Selecione um produto")
            return
        sku = sel[0]
        if messagebox.askyesno("Confirmar", f"Remover {sku}?"):
            # Try API (admin required). If error, fallback to local.
            if getattr(self, "token", None):
                code, resp = self._api_request("DELETE", f"/products/{sku}")
                if code == 200:
                    self.refresh_list()
                    return
            self.inv.remove_product(sku, user=self.user)
            self.refresh_list()

    # --- simple API helpers ---
    def _api_request(
        self,
        method: str,
        path: str,
        data: "Optional[Dict[str, str]]" = None,
        json_data: "Optional[Dict[str, Any]]" = None,
    ) -> "tuple[Optional[int], Any]":
        import urllib.request, urllib.error, urllib.parse

        url = (getattr(self, "api_base", "http://127.0.0.1:8000")).rstrip("/") + path
        headers = {}
        if getattr(self, "token", None):
            headers["Authorization"] = f"Bearer {self.token}"
        if json_data is not None:
            body = bytes(__import__("json").dumps(json_data), "utf-8")
            headers["Content-Type"] = "application/json"
        elif data is not None:
            body = urllib.parse.urlencode(data).encode()
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        else:
            body = None
        req = urllib.request.Request(url, data=body, method=method)
        for k, v in headers.items():
            req.add_header(k, v)
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                raw = r.read().decode("utf-8")
                try:
                    return r.getcode(), __import__("json").loads(raw)
                except Exception:
                    return r.getcode(), raw
        except urllib.error.HTTPError as e:
            try:
                return e.code, __import__("json").loads(e.read().decode())
            except Exception:
                return e.code, str(e)
        except Exception as e:
            return None, str(e)

    def show_alerts(self) -> None:
        low = self.inv.low_stock()
        if not low:
            messagebox.showinfo("Alertas", "Nenhum produto com baixo estoque")
            return
        s = "Produtos com baixo estoque:\n"
        for sku, p in low.items():
            s += f"{sku}: {p['name']} (qty={p['qty']} min={p.get('min_qty', 1)})\n"
        messagebox.showwarning("ALERTA", s)

    def _create_admin_via_gui(self) -> None:
        # prompt for admin password and create admin
        pwd = simpledialog.askstring(
            "Criar admin",
            'Informe a senha do admin (será criada como usuário "admin"):',
            parent=self,
        )
        if not pwd:
            return
        import auth

        auth.init_admin(pwd, str(self.inv.storage_path))
        messagebox.showinfo("Admin", "Admin criado. Use este usuário para login.")

    def _export_logs_via_gui(self) -> None:
        import auth

        out = auth.export_logs(str(self.inv.storage_path), None)
        messagebox.showinfo("Logs", f"Logs exportados para {out}")

    # Override login to try API first
    def _ensure_login(self, storage_path: str) -> None:
        # try API login if available, otherwise fall back to local
        try:
            import auth
        except Exception:
            auth = None

        # if no users exist locally, inform user
        try:
            from pathlib import Path
            import json

            p = Path(storage_path)
            data = None
            if p.exists():
                with p.open("r", encoding="utf-8") as f:
                    data = json.load(f)
        except Exception:
            data = None
        users = (data or {}).get("users", {})
        if not users and auth:
            messagebox.showinfo(
                "Login",
                "Nenhum usuário encontrado localmente. Use o admin via CLI para criar um usuário.",
            )

        # simple login dialog
        dlg = tk.Toplevel(self)
        dlg.title("Login")
        dlg.transient(self)
        dlg.grab_set()
        ttk.Label(dlg, text="Usuário").grid(row=0, column=0, padx=8, pady=6)
        user_var = tk.StringVar()
        ttk.Entry(dlg, textvariable=user_var).grid(row=0, column=1, padx=8, pady=6)
        ttk.Label(dlg, text="Senha").grid(row=1, column=0, padx=8, pady=6)
        pass_var = tk.StringVar()
        ttk.Entry(dlg, textvariable=pass_var, show="*").grid(
            row=1, column=1, padx=8, pady=6
        )

        def do_login():
            uname = user_var.get().strip()
            pwd = pass_var.get()
            if not uname or not pwd:
                messagebox.showwarning("Login", "Informe usuário e senha")
                return
            # try API first
            self.api_base = "http://127.0.0.1:8000"
            code, resp = self._api_request(
                "POST", "/auth/token", data={"username": uname, "password": pwd}
            )
            if code == 200 and isinstance(resp, dict) and resp.get("access_token"):
                self.token = resp["access_token"]
                self.user = uname
                dlg.destroy()
                return
            # fallback to local auth if available
            if auth:
                ok = auth.verify_user(uname, pwd, storage_path)
                if ok:
                    self.user = uname
                    dlg.destroy()
                    return
            messagebox.showerror("Login", "Credenciais inválidas (API/local)")

        ttk.Button(dlg, text="Entrar", command=do_login).grid(
            row=2, column=0, columnspan=2, pady=8
        )
        self.wait_window(dlg)


if __name__ == "__main__":
    app = InventoryGUI()
    app.mainloop()

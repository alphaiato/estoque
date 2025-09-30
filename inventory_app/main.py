import argparse
from pathlib import Path
import importlib

try:
    mod = importlib.import_module("inventory_app.inventory")
    InventoryClass = getattr(mod, "Inventory")
except Exception:
    mod = importlib.import_module("inventory")
    InventoryClass = getattr(mod, "Inventory")

DEFAULT_STORAGE = Path(__file__).parent / "data" / "storage.json"


def parse_args():
    p = argparse.ArgumentParser(description="Controle simples de estoque")
    sub = p.add_subparsers(dest="cmd")

    sub.add_parser("list", help="Listar produtos")

    add = sub.add_parser("add", help="Adicionar produto")
    add.add_argument("sku")
    add.add_argument("name")
    add.add_argument("qty", type=int)
    add.add_argument("--min", type=int, default=1, dest="min_qty")
    add.add_argument(
        "--auto",
        action="store_true",
        dest="auto_sku",
        help="Gerar SKU automaticamente se vazio",
    )

    remove = sub.add_parser("remove", help="Remover produto")
    remove.add_argument("sku")

    in_p = sub.add_parser("in", help="Registrar entrada de estoque")
    in_p.add_argument("sku")
    in_p.add_argument("qty", type=int)

    out_p = sub.add_parser("out", help="Registrar saída de estoque")
    out_p.add_argument("sku")
    out_p.add_argument("qty", type=int)

    sub.add_parser("alert", help="Listar produtos com baixo estoque")
    init_admin = sub.add_parser("init-admin", help="Criar usuário admin")
    init_admin.add_argument("password")

    create_user = sub.add_parser("create-user", help="Criar novo usuário (admin only)")
    create_user.add_argument("admin_user")
    create_user.add_argument("admin_password")
    create_user.add_argument("new_user")
    create_user.add_argument("new_password")

    buylist = sub.add_parser(
        "buylist", help="Exportar lista de compras (baixo estoque)"
    )
    buylist.add_argument(
        "--csv", help="Caminho para exportar CSV", dest="csv", default=None
    )

    export_logs = sub.add_parser("export-logs", help="Exportar logs para arquivo JSON")
    export_logs.add_argument(
        "--dest", help="Caminho destino (opcional)", dest="dest", default=None
    )

    p.add_argument(
        "--storage", default=str(DEFAULT_STORAGE), help="Caminho para storage JSON"
    )
    return p.parse_args()


def main():
    args = parse_args()
    inv = InventoryClass(args.storage)
    # unify storage path for auth helpers
    storage = args.storage

    if args.cmd == "list":
        for sku, p in inv.list_products().items():
            print(f"{sku}: {p['name']} - qty={p['qty']} (min={p.get('min_qty', 1)})")
    elif args.cmd == "add":
        sku_arg = args.sku if args.sku else None
        if args.auto_sku and not sku_arg:
            sku_used = inv.add_product(None, args.name, args.qty, args.min_qty)
        else:
            sku_used = inv.add_product(sku_arg, args.name, args.qty, args.min_qty)
        print(f"Produto adicionado (SKU: {sku_used})")
    elif args.cmd == "remove":
        inv.remove_product(args.sku)
        print("Produto removido")
    elif args.cmd == "in":
        ok = inv.entries(args.sku, args.qty)
        print("Entrada registrada" if ok else "Produto não encontrado")
    elif args.cmd == "out":
        ok = inv.exits(args.sku, args.qty)
        print("Saída registrada" if ok else "Produto não encontrado")
    elif args.cmd == "alert":
        low = inv.low_stock()
        if not low:
            print("Nenhum produto com baixo estoque")
        else:
            print("ALERTA: produtos com baixo estoque:")
            for sku, p in low.items():
                print(f" - {sku}: {p['name']} qty={p['qty']} min={p.get('min_qty', 1)}")
    elif args.cmd == "init-admin":
        import auth

        auth.init_admin(args.password, storage)
        print("Admin inicializado")
    elif args.cmd == "create-user":
        import auth

        ok = auth.create_user(
            args.admin_user,
            args.admin_password,
            args.new_user,
            args.new_password,
            storage,
        )
        print(
            "Usuário criado"
            if ok
            else "Falha ao criar usuário (verifique credenciais admin)"
        )
    elif args.cmd == "buylist":
        low = inv.to_buy()
        if not low:
            print("Nenhum produto com baixo estoque")
        else:
            if args.csv:
                import csv

                with open(args.csv, "w", newline="", encoding="utf-8") as f:
                    w = csv.writer(f)
                    w.writerow(["sku", "name", "qty", "min_qty"])
                    for sku, p in low.items():
                        w.writerow([sku, p.get("name"), p.get("qty"), p.get("min_qty")])
                print(f"Buylist exportada para {args.csv}")
            else:
                for sku, p in low.items():
                    print(
                        f"{sku}: {p['name']} qty={p['qty']} min={p.get('min_qty', 1)}"
                    )
    elif args.cmd == "export-logs":
        import auth

        out = auth.export_logs(storage, args.dest)
        print(f"Logs exportados para {out}")
    else:
        print("Use --help para ver os comandos")


if __name__ == "__main__":
    main()

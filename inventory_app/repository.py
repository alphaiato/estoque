from typing import Optional
from inventory_app.db import SessionLocal, User, Product
from passlib.hash import pbkdf2_sha256


def get_or_create_admin(username: str = "admin", password: str = "adminpass") -> User:
    """Ensure an admin user exists and return it."""
    with SessionLocal() as db:
        user = db.query(User).filter(User.username == username).first()
        if user:
            return user
        hashed = pbkdf2_sha256.hash(password)
        user = User(username=username, password_hash=hashed, role="admin")
        db.add(user)
        db.commit()
        db.refresh(user)
        return user


def create_product(
    name: str, qty: int = 0, min_qty: int = 1, sku: Optional[str] = None
) -> Product:
    with SessionLocal() as db:
        if sku:
            exists = db.query(Product).filter(Product.sku == sku).first()
            if exists:
                raise ValueError("SKU exists")
            p = Product(sku=sku, name=name, qty=qty, min_qty=min_qty)
        else:
            last = db.query(Product).order_by(Product.id.desc()).first()
            # Ensure we operate on Python ints, not SQLAlchemy column types
            next_id = (int(last.id) + 1) if last and hasattr(last, "id") else 1000
            sku = f"MAT-{next_id:07d}"
            p = Product(sku=sku, name=name, qty=qty, min_qty=min_qty)
        db.add(p)
        db.commit()
        db.refresh(p)
        return p


def get_products() -> list[Product]:
    with SessionLocal() as db:
        return db.query(Product).all()


def low_stock() -> list[Product]:
    with SessionLocal() as db:
        return db.query(Product).filter(Product.qty <= Product.min_qty).all()


def get_by_sku(sku: str) -> Optional[Product]:
    with SessionLocal() as db:
        return db.query(Product).filter(Product.sku == sku).first()


def change_qty(sku: str, delta: int) -> Optional[Product]:
    with SessionLocal() as db:
        p = db.query(Product).filter(Product.sku == sku).first()
        if not p:
            return None
        # ensure arithmetic uses Python ints (SQLAlchemy attributes can be typed)
        new_qty = int(p.qty) + int(delta)
        if new_qty < 0:
            new_qty = 0
        # p.qty is a SQLAlchemy instrumented attribute; mypy treats it as Column[int].
        # At runtime this assignment is fine; silence mypy for this line.
        p.qty = new_qty  # type: ignore[assignment]
        db.add(p)
        db.commit()
        db.refresh(p)
        return p


def delete_product(sku: str) -> bool:
    with SessionLocal() as db:
        p = db.query(Product).filter(Product.sku == sku).first()
        if not p:
            return False
        db.delete(p)
        db.commit()
        return True

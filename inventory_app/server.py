from fastapi import FastAPI, HTTPException, Depends, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pydantic import BaseModel
from typing import List, Optional
from inventory_app.db import SessionLocal, init_db, User, LogEntry
from inventory_app import repository
from passlib.hash import pbkdf2_sha256
from jose import jwt
from datetime import datetime, timedelta, timezone
import os
import secrets

# SECRET_KEY should be provided via env var in production. If missing, generate an ephemeral key
SECRET_KEY = os.getenv("INVENTORY_SECRET_KEY")
if not SECRET_KEY:
    # generate a temporary key but warn — this is insecure for production
    SECRET_KEY = secrets.token_urlsafe(32)
    print(
        "WARNING: INVENTORY_SECRET_KEY not set; using an ephemeral secret. Set env var INVENTORY_SECRET_KEY for production."
    )
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24

from contextlib import asynccontextmanager

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # startup
    init_db()
    yield
    # shutdown (nothing to do for now)


app = FastAPI(lifespan=lifespan)


class ProductIn(BaseModel):
    sku: Optional[str] = None
    name: str
    qty: int
    min_qty: int = 1


class QtyChange(BaseModel):
    delta: int


class Token(BaseModel):
    access_token: str
    token_type: str


class UserCreate(BaseModel):
    username: str
    password: str
    role: Optional[str] = "user"


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(
            minutes=ACCESS_TOKEN_EXPIRE_MINUTES
        )
    # Use integer timestamp to avoid timezone serialization issues
    to_encode.update({"exp": int(expire.timestamp())})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_current_user(token: str = Depends(oauth2_scheme), db=Depends(get_db)):
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
    except Exception:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
    user = db.query(User).filter(User.username == username).first()
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
    return user


def admin_required(current_user: User = Depends(get_current_user)):
    if getattr(current_user, "role", "user") != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Admin privileges required"
        )
    return current_user


@app.post("/auth/token", response_model=Token)
def login_for_access_token(
    form_data: OAuth2PasswordRequestForm = Depends(), db=Depends(get_db)
):
    user = db.query(User).filter(User.username == form_data.username).first()
    if not user or not pbkdf2_sha256.verify(form_data.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
        )
    access_token = create_access_token(data={"sub": user.username, "role": user.role})
    return {"access_token": access_token, "token_type": "bearer"}


@app.get("/products", response_model=List[ProductIn])
def list_products(db=Depends(get_db)):
    prods = repository.get_products()
    return [
        ProductIn(sku=p.sku, name=p.name, qty=p.qty, min_qty=p.min_qty) for p in prods
    ]


@app.post("/products")
def create_product(
    inp: ProductIn, db=Depends(get_db), current_user: User = Depends(admin_required)
):
    # delegate creation logic to repository to keep single responsibility
    try:
        p = repository.create_product(
            name=inp.name, qty=inp.qty, min_qty=inp.min_qty, sku=inp.sku
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    # create log entry in current DB session to record who created it
    # repository.create_product already committed the product; add a log linked to current_user
    log = LogEntry(
        user=current_user.username,
        action="create_product",
        meta={"sku": p.sku, "name": p.name, "qty": p.qty, "min_qty": p.min_qty},
    )
    db.add(log)
    db.commit()
    return {"sku": p.sku}


@app.get("/buylist")
def buylist(db=Depends(get_db)):
    items = repository.low_stock()
    return [
        {"sku": i.sku, "name": i.name, "qty": i.qty, "min_qty": i.min_qty}
        for i in items
    ]


@app.post("/users")
def create_user(
    inp: UserCreate, db=Depends(get_db), current_user: User = Depends(admin_required)
):
    exists = db.query(User).filter(User.username == inp.username).first()
    if exists:
        raise HTTPException(status_code=400, detail="User exists")
    hashed = pbkdf2_sha256.hash(inp.password)
    user = User(username=inp.username, password_hash=hashed, role=inp.role or "user")
    db.add(user)
    db.flush()
    log = LogEntry(
        user=current_user.username,
        action="create_user",
        meta={"created": inp.username, "role": user.role},
    )
    db.add(log)
    db.commit()
    return {"username": user.username, "role": user.role}


@app.get("/logs")
def get_logs(db=Depends(get_db), current_user: User = Depends(admin_required)):
    logs = db.query(LogEntry).order_by(LogEntry.ts.desc()).all()
    return [
        {
            "id": entry.id,
            "ts": entry.ts.isoformat(),
            "user": entry.user,
            "action": entry.action,
            "meta": entry.meta,
        }
        for entry in logs
    ]


@app.patch("/products/{sku}/qty")
def change_product_qty(
    sku: str,
    payload: QtyChange,
    db=Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    delta = int(payload.delta)
    p = repository.change_qty(sku, delta)
    if p is None:
        raise HTTPException(status_code=404, detail="Not found")
    # add log in current session
    log = LogEntry(
        user=current_user.username,
        action="change_qty",
        meta={"sku": sku, "delta": delta, "qty": p.qty},
    )
    db.add(log)
    db.commit()
    return {"sku": sku, "qty": p.qty}


@app.delete("/products/{sku}")
def delete_product(
    sku: str, db=Depends(get_db), current_user: User = Depends(admin_required)
):
    # let repository handle deletion
    # read product name before deletion for logging
    prod = repository.get_by_sku(sku)
    if not prod:
        raise HTTPException(status_code=404, detail="Not found")
    ok = repository.delete_product(sku)
    if not ok:
        raise HTTPException(status_code=500, detail="Failed to delete")
    log = LogEntry(
        user=current_user.username,
        action="delete_product",
        meta={"sku": sku, "name": prod.name},
    )
    db.add(log)
    db.commit()
    return {"deleted": sku}

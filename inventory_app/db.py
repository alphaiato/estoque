from sqlalchemy import Column, Integer, String, DateTime, JSON, create_engine, func
from sqlalchemy.orm import declarative_base, sessionmaker
from typing import Any
import os

# Allow override via env var (e.g., Postgres: postgresql+psycopg://user:pass@host:5432/dbname)
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./inventory.db")

engine_kwargs = {}
if DATABASE_URL.startswith("sqlite"):
    engine_kwargs["connect_args"] = {"check_same_thread": False}

engine = create_engine(DATABASE_URL, **engine_kwargs)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base: Any = declarative_base()


class Product(Base):
    __tablename__ = "products"
    id = Column(Integer, primary_key=True, index=True)
    sku = Column(String, unique=True, index=True, nullable=False)
    name = Column(String, nullable=False)
    qty = Column(Integer, default=0)
    min_qty = Column(Integer, default=1)


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True, nullable=False)
    password_hash = Column(String, nullable=False)
    role = Column(String, default="user")


class LogEntry(Base):
    __tablename__ = "logs"
    id = Column(Integer, primary_key=True, index=True)
    ts = Column(DateTime(timezone=True), server_default=func.now())
    user = Column(String)
    action = Column(String)
    meta = Column(JSON)


def init_db():
    Base.metadata.create_all(bind=engine)

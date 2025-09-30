import os
from fastapi.testclient import TestClient
from inventory_app.server import app
from inventory_app.db import SessionLocal


def test_testclient_closes_db_connections():
    client = TestClient(app)
    # perform a lightweight request
    r = client.get("/products")
    assert r.status_code in (200,)
    # close the client to release DB handles
    client.close()

    # Now ensure we can create a fresh session without sqlite file locking errors
    s = SessionLocal()
    try:
        # a quick no-op query
        s.execute("SELECT 1")
    finally:
        s.close()

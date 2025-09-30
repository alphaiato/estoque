import os
import unittest
from fastapi.testclient import TestClient

# Ensure we use a separate test database
os.environ["INVENTORY_SECRET_KEY"] = "testsecret"

class TestAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Set DB for this test
        os.environ["DATABASE_URL"] = "sqlite:///test_inventory.db"
        from inventory_app.server import app
        from inventory_app.db import init_db
        from inventory_app.repository import get_or_create_admin

        init_db()
        cls.client = TestClient(app)
        # ensure admin user exists
        get_or_create_admin()

    @classmethod
    def tearDownClass(cls):
        import os

        # Close TestClient to ensure DB connections are closed and file is not locked
        try:
            cls.client.close()
        except Exception:
            pass
        if os.path.exists("test_inventory.db"):
            try:
                os.remove("test_inventory.db")
            except PermissionError:
                pass

    def test_api_endpoints(self):
        client = self.__class__.client
        # smoke test API endpoints quickly
        r = client.post("/auth/token", data={"username": "admin", "password": "adminpass"})
        assert r.status_code == 200
        token = r.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        r2 = client.post(
            "/products",
            json={"name": "Produto API", "qty": 5, "min_qty": 2},
            headers=headers,
        )
        assert r2.status_code == 200
        sku = r2.json()["sku"]
        r3 = client.patch(f"/products/{sku}/qty", json={"delta": -3}, headers=headers)
        assert r3.status_code == 200
        r4 = client.get("/products")
        assert r4.status_code == 200
        r5 = client.get("/buylist")
        assert r5.status_code in (200,)


if __name__ == "__main__":
    unittest.main()

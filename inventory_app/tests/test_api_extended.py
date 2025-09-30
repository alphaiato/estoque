import os
import unittest
from fastapi.testclient import TestClient

os.environ["INVENTORY_SECRET_KEY"] = "testsecret"

# Import after setting env in setUpClass
client = None


class TestAPIExtended(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Set DB for this test
        os.environ["DATABASE_URL"] = "sqlite:///test_inventory_extended.db"
        from inventory_app.server import app
        from inventory_app.db import init_db
        from inventory_app.repository import get_or_create_admin

        init_db()
        global client
        client = TestClient(app)
        # ensure admin user exists and cleanup old test user
        get_or_create_admin()
        from inventory_app.db import SessionLocal, User

        with SessionLocal() as db:
            db.query(User).filter(User.username == "user1").delete()
            db.commit()

    @classmethod
    def tearDownClass(cls):
        import os

        # Attempt to remove DB file if it's not locked by the test client.
        # On Windows the file can be locked until process exit; ignore failures.
        try:
            try:
                client.close()
            except Exception:
                pass
            if os.path.exists("test_inventory_extended.db"):
                os.remove("test_inventory_extended.db")
        except PermissionError:
            pass

    def _token(self, user="admin", password="adminpass"):
        r = client.post("/auth/token", data={"username": user, "password": password})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()["access_token"]

    def test_create_user_and_forbidden_actions(self):
        token = self._token()
        headers = {"Authorization": f"Bearer {token}"}
        # create normal user
        r = client.post(
            "/users",
            json={"username": "user1", "password": "p1", "role": "user"},
            headers=headers,
        )
        self.assertEqual(r.status_code, 200, r.text)
        # login with new user
        r2 = client.post("/auth/token", data={"username": "user1", "password": "p1"})
        self.assertEqual(r2.status_code, 200, r2.text)
        user_token = r2.json()["access_token"]
        user_headers = {"Authorization": f"Bearer {user_token}"}
        # attempt forbidden create product
        r3 = client.post(
            "/products",
            json={"name": "X", "qty": 1, "min_qty": 1},
            headers=user_headers,
        )
        self.assertEqual(r3.status_code, 403)
        # admin can create product
        r4 = client.post(
            "/products", json={"name": "Y", "qty": 2, "min_qty": 1}, headers=headers
        )
        self.assertEqual(r4.status_code, 200, r4.text)
        sku = r4.json()["sku"]
        # logs endpoint (admin only)
        r5 = client.get("/logs", headers=headers)
        self.assertEqual(r5.status_code, 200, r5.text)
        r6 = client.get("/logs", headers=user_headers)
        self.assertEqual(r6.status_code, 403)
        # qty change with new Pydantic model
        r7 = client.patch(f"/products/{sku}/qty", json={"delta": -1}, headers=headers)
        self.assertEqual(r7.status_code, 200, r7.text)


if __name__ == "__main__":
    unittest.main()

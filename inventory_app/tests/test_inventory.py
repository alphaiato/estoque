import unittest
from pathlib import Path
import tempfile

from inventory_app.inventory import Inventory


class TestInventory(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.storage = Path(self.tmpdir.name) / "storage.json"
        self.inv = Inventory(str(self.storage))

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_add_and_get(self):
        self.inv.add_product("sku1", "Produto 1", 10, min_qty=2)
        p = self.inv.get("sku1")
        self.assertIsNotNone(p)
        self.assertIsInstance(p, dict)
        self.assertEqual(p.get("name"), "Produto 1")
        self.assertEqual(p.get("qty"), 10)

    def test_entries_and_exits(self):
        self.inv.add_product("sku2", "Produto 2", 5, min_qty=1)
        self.inv.entries("sku2", 5)
        p2 = self.inv.get("sku2")
        self.assertIsNotNone(p2)
        self.assertEqual(p2.get("qty"), 10)
        self.inv.exits("sku2", 3)
        p2b = self.inv.get("sku2")
        self.assertIsNotNone(p2b)
        self.assertEqual(p2b.get("qty"), 7)

    def test_low_stock(self):
        self.inv.add_product("sku3", "Produto 3", 1, min_qty=2)
        low = self.inv.low_stock()
        self.assertIn("sku3", low)


if __name__ == "__main__":
    unittest.main()

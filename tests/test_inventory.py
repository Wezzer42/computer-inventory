import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from inventory import ISSUED, RETIRED, STOCK, Inventory, InventoryError


class InventoryTest(unittest.TestCase):
    def setUp(self):
        self.inv = Inventory(":memory:")
        self.inv.add("ПК-001", "Компьютер", "Lenovo M70q")

    def tearDown(self):
        self.inv.close()

    def test_new_item_is_in_stock(self):
        self.assertEqual(self.inv.items(), [("ПК-001", "Компьютер", "Lenovo M70q", STOCK, "")])

    def test_duplicate_number_rejected(self):
        with self.assertRaises(InventoryError):
            self.inv.add("ПК-001", "Ноутбук", "Acer")

    def test_assign_and_return(self):
        self.inv.assign("ПК-001", "Иванов И. И.")
        self.assertEqual(self.inv.items(ISSUED)[0][4], "Иванов И. И.")
        with self.assertRaises(InventoryError):
            self.inv.assign("ПК-001", "Петров П. П.")
        self.inv.give_back("ПК-001")
        self.assertEqual(len(self.inv.items(STOCK)), 1)

    def test_retired_cannot_be_assigned(self):
        self.inv.retire("ПК-001")
        self.assertEqual(len(self.inv.items(RETIRED)), 1)
        with self.assertRaises(InventoryError):
            self.inv.assign("ПК-001", "Иванов И. И.")

    def test_unknown_item(self):
        with self.assertRaises(InventoryError):
            self.inv.history("НЕТ")

    def test_history(self):
        self.inv.assign("ПК-001", "Иванов И. И.")
        self.assertEqual([a for _, a in self.inv.history("ПК-001")],
                         ["добавлено", "выдано: Иванов И. И."])

    def test_export_csv(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "list.csv")
            self.assertEqual(self.inv.export_csv(path), 1)
            with open(path, encoding="utf-8-sig") as file:
                self.assertIn("ПК-001;Компьютер", file.read())


if __name__ == "__main__":
    unittest.main()

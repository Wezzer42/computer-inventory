"""Учёт компьютерной техники в организации."""
import argparse
import csv
import sqlite3
import sys
from datetime import datetime

STOCK, ISSUED, RETIRED = "на складе", "выдано", "списано"


class InventoryError(Exception):
    """Нарушено правило учёта."""


class Inventory:
    def __init__(self, path="inventory.db"):
        self.db = sqlite3.connect(path)
        self.db.execute("PRAGMA foreign_keys = ON")
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS equipment (
                inv_no TEXT PRIMARY KEY, kind TEXT NOT NULL, model TEXT NOT NULL,
                status TEXT NOT NULL, employee TEXT);
            CREATE TABLE IF NOT EXISTS history (
                id INTEGER PRIMARY KEY,
                inv_no TEXT NOT NULL REFERENCES equipment (inv_no),
                moment TEXT NOT NULL, action TEXT NOT NULL);
        """)

    def close(self):
        self.db.close()

    def _log(self, inv_no, action):
        moment = datetime.now().strftime("%Y-%m-%d %H:%M")
        self.db.execute("INSERT INTO history (inv_no, moment, action) VALUES (?, ?, ?)",
                        (inv_no, moment, action))

    def _status(self, inv_no):
        row = self.db.execute("SELECT status FROM equipment WHERE inv_no = ?",
                              (inv_no,)).fetchone()
        if row is None:
            raise InventoryError(f"Техника {inv_no} не найдена")
        return row[0]

    def _change(self, inv_no, status, employee, action):
        with self.db:
            self.db.execute("UPDATE equipment SET status = ?, employee = ? WHERE inv_no = ?",
                            (status, employee, inv_no))
            self._log(inv_no, action)

    def add(self, inv_no, kind, model):
        try:
            with self.db:
                self.db.execute("INSERT INTO equipment VALUES (?, ?, ?, ?, NULL)",
                                (inv_no, kind, model, STOCK))
                self._log(inv_no, "добавлено")
        except sqlite3.IntegrityError:
            raise InventoryError(f"Номер {inv_no} уже занят") from None

    def assign(self, inv_no, employee):
        status = self._status(inv_no)
        if status != STOCK:
            raise InventoryError(f"Нельзя выдать {inv_no}: {status}")
        self._change(inv_no, ISSUED, employee, f"выдано: {employee}")

    def give_back(self, inv_no):
        if self._status(inv_no) != ISSUED:
            raise InventoryError(f"Техника {inv_no} не выдана")
        self._change(inv_no, STOCK, None, "возвращено на склад")

    def retire(self, inv_no):
        if self._status(inv_no) == RETIRED:
            raise InventoryError(f"Техника {inv_no} уже списана")
        self._change(inv_no, RETIRED, None, "списано")

    def items(self, status=None):
        return self.db.execute(
            "SELECT inv_no, kind, model, status, COALESCE(employee, '') FROM equipment "
            "WHERE ? IS NULL OR status = ? ORDER BY inv_no", (status, status)).fetchall()

    def history(self, inv_no):
        self._status(inv_no)
        return self.db.execute("SELECT moment, action FROM history WHERE inv_no = ? ORDER BY id",
                               (inv_no,)).fetchall()

    def export_csv(self, path):
        rows = self.items()
        with open(path, "w", newline="", encoding="utf-8-sig") as file:
            writer = csv.writer(file, delimiter=";")
            writer.writerow(["Номер", "Тип", "Модель", "Состояние", "Сотрудник"])
            writer.writerows(rows)
        return len(rows)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="inventory.db", help="файл базы данных")
    sub = parser.add_subparsers(dest="command", required=True)
    for name, fields in {"add": ["inv_no", "kind", "model"], "assign": ["inv_no", "employee"],
                         "return": ["inv_no"], "retire": ["inv_no"],
                         "history": ["inv_no"]}.items():
        command = sub.add_parser(name)
        for field in fields:
            command.add_argument(field)
    sub.add_parser("list").add_argument("--status", choices=[STOCK, ISSUED, RETIRED])
    sub.add_parser("export").add_argument("path")
    args = parser.parse_args(argv)

    inventory = Inventory(args.db)
    try:
        if args.command == "add":
            inventory.add(args.inv_no, args.kind, args.model)
        elif args.command == "assign":
            inventory.assign(args.inv_no, args.employee)
        elif args.command == "return":
            inventory.give_back(args.inv_no)
        elif args.command == "retire":
            inventory.retire(args.inv_no)
        elif args.command == "list":
            for row in inventory.items(args.status):
                print(" | ".join(row))
        elif args.command == "history":
            for row in inventory.history(args.inv_no):
                print(" | ".join(row))
        elif args.command == "export":
            print("Выгружено записей:", inventory.export_csv(args.path))
    except InventoryError as error:
        print(f"Ошибка: {error}", file=sys.stderr)
        return 1
    finally:
        inventory.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())

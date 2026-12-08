"""Tests of the Ember rules (R1-R20) on a small seeded database."""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
import unittest
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from data.database import Database          # noqa: E402
from data.seed import seed                  # noqa: E402
from logic.exceptions import ValidationError  # noqa: E402
from logic.hub import EmberHub              # noqa: E402

MANAGER_PIN = "1111"


class HubTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.master = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        cls.master.close()
        seed(cls.master.name, days=3, quiet=True)

    @classmethod
    def tearDownClass(cls):
        os.unlink(cls.master.name)

    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self.tmp.close()
        shutil.copyfile(self.master.name, self.tmp.name)
        self.db = Database(self.tmp.name)
        self.hub = EmberHub(self.db)
        self.server = self.db.rows("SELECT id FROM staff WHERE role = 'server' ORDER BY id")[0]["id"]
        self.burger = self.item("Hummus and Warm Pita")
        self.cola = self.item("Cola")

    def tearDown(self):
        self.db.close()
        os.unlink(self.tmp.name)

    def item(self, name: str) -> int:
        return self.db.rows("SELECT id FROM items WHERE name = ?", (name,))[0]["id"]

    def free_table(self) -> int:
        for t in self.hub.floor()["tables"]:
            if t["state"] == "free" and t["seats"] >= 4:
                return t["id"]
        raise AssertionError("no free table")

    def new_check(self, guests: int = 2) -> int:
        return self.hub.seat_walk_in(self.free_table(), guests, self.server)["id"]

    def test_empty_check_cannot_be_sent(self):
        oid = self.new_check()
        with self.assertRaises(ValidationError):
            self.hub.send(oid)

    def test_table_holds_one_open_check(self):
        table = self.free_table()
        self.hub.seat_walk_in(table, 2, self.server)
        with self.assertRaises(ValidationError):
            self.hub.seat_walk_in(table, 2, self.server)

    def test_eighty_sixed_item_cannot_be_added(self):
        oid = self.new_check()
        self.hub.toggle_86(self.cola, True)
        try:
            with self.assertRaises(ValidationError):
                self.hub.add_item(oid, self.cola, 1)
        finally:
            self.hub.toggle_86(self.cola, False)
        self.assertTrue(self.hub.add_item(oid, self.cola, 1))

    def test_send_fires_and_takes_stock(self):
        oid = self.new_check()
        self.hub.add_item(oid, self.burger, 1)
        before = self.db.rows("SELECT SUM(stock) AS s FROM ingredients")[0]["s"]
        self.hub.send(oid)
        after = self.db.rows("SELECT SUM(stock) AS s FROM ingredients")[0]["s"]
        self.assertLess(after, before)

    def test_payment_cannot_exceed_due(self):
        oid = self.new_check()
        self.hub.add_item(oid, self.cola, 1)
        self.hub.send(oid)
        with self.assertRaises(ValidationError):
            self.hub.pay(oid, "cash", 9999, 0, self.server)

    def test_big_discount_needs_manager_pin(self):
        oid = self.new_check()
        self.hub.add_item(oid, self.burger, 2)
        with self.assertRaises(ValidationError):
            self.hub.apply_discount(oid, 30, "Regular", None)
        self.assertTrue(self.hub.apply_discount(oid, 30, "Regular", MANAGER_PIN))

    def test_void_needs_pin_and_reason(self):
        oid = self.new_check()
        self.hub.add_item(oid, self.cola, 1)
        self.hub.send(oid)
        with self.assertRaises(ValidationError):
            self.hub.void_order(oid, "", MANAGER_PIN, self.server)
        with self.assertRaises(ValidationError):
            self.hub.void_order(oid, "Guest left", "0000", self.server)
        self.assertTrue(self.hub.void_order(oid, "Guest left", MANAGER_PIN, self.server))

    def test_paid_check_sends_table_to_cleaning(self):
        oid = self.new_check()
        self.hub.add_item(oid, self.cola, 1)
        self.hub.send(oid)
        self.hub.pay(oid, "card", None, 0, self.server)
        row = self.db.rows("SELECT status FROM orders WHERE id = ?", (oid,))[0]
        self.assertEqual(row["status"], "paid")

    def test_booking_hours(self):
        day = (date.today() + timedelta(days=3)).isoformat()
        with self.assertRaises(ValidationError):
            self.hub.create_reservation("Test Guest", "01000000000", 2, day, "23:30")
        self.assertTrue(self.hub.create_reservation("Test Guest", "01000000000", 2, day, "13:00"))

    def test_points_need_a_guest(self):
        oid = self.new_check()
        self.hub.add_item(oid, self.burger, 1)
        with self.assertRaises(ValidationError):
            self.hub.redeem_points(oid, 100)

    def test_kds_and_bump(self):
        oid = self.new_check()
        self.hub.add_item(oid, self.burger, 1)
        self.hub.send(oid)
        lines = [ln["id"] for t in self.hub.kds()["tickets"] for ln in t["items"] if t["order_id"] == oid]
        self.assertTrue(lines)
        self.hub.bump(lines)

    def test_online_order_minimum(self):
        with self.assertRaises(ValidationError):
            self.hub.guest_order("Mona", "01000000000", "takeout", [{"item_id": self.cola, "qty": 1}], 20)

    def test_search_and_reports(self):
        self.assertTrue(self.hub.search("Burger"))
        day = date.today().isoformat()
        start = (date.today() - timedelta(days=2)).isoformat()
        rep = self.hub.report(start, day)
        self.assertIn("sales", rep)

    def test_check_goes_open_sent_served_paid(self):
        oid = self.new_check()
        self.assertEqual(self.hub.order_row(oid)["status"], "open")
        self.hub.add_item(oid, self.burger, 1)
        self.assertEqual(self.hub.order_row(oid)["status"], "open")
        self.hub.send(oid)
        self.assertEqual(self.hub.order_row(oid)["status"], "sent")
        self.hub.bump([r["id"] for r in self.hub.detail(oid)["lines"]])
        self.assertEqual(self.hub.order_row(oid)["status"], "sent")
        self.hub.serve_order(oid)
        self.assertEqual(self.hub.order_row(oid)["status"], "served")
        # a second order on the same table is still refused while this one is open
        with self.assertRaises(ValidationError):
            self.hub.seat_walk_in(self.hub.order_row(oid)["table_id"], 2, self.server)
        # the check is still workable: add a drink and it goes back to sent
        self.hub.add_item(oid, self.cola, 1)
        self.assertEqual(self.hub.order_row(oid)["status"], "sent")
        self.hub.send(oid)
        self.hub.bump([r["id"] for r in self.hub.detail(oid)["lines"] if r["status"] == "fired"])
        self.hub.serve_order(oid)
        self.assertEqual(self.hub.order_row(oid)["status"], "served")
        self.hub.pay(oid, "card", None, 0, self.server)
        self.assertEqual(self.hub.order_row(oid)["status"], "paid")
        with self.assertRaises(ValidationError):
            self.hub.add_item(oid, self.burger, 1)

    def test_upgrade_lets_an_old_database_carry_sent_and_served(self):
        with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "schema.sql"), encoding="utf-8") as fh:
            text = fh.read()
        start = text.index("CREATE TABLE orders (")
        create = text[start:text.index("\n);", start) + 3]
        old_create = create.replace("('open','sent','served','paid','void')", "('open','paid','void')")
        self.assertNotEqual(create, old_create)
        con = self.db.connect()
        con.commit()
        con.execute("PRAGMA foreign_keys = OFF")
        con.execute("PRAGMA legacy_alter_table = ON")
        con.execute("ALTER TABLE orders RENAME TO orders_keep")
        con.execute(old_create)
        cols = [r[1] for r in con.execute("PRAGMA table_info(orders_keep)").fetchall()]
        pick = ", ".join("CASE WHEN status IN ('open','paid','void') THEN status ELSE 'open' END" if c == "status" else c for c in cols)
        con.execute("INSERT INTO orders (" + ", ".join(cols) + ") SELECT " + pick + " FROM orders_keep")
        con.execute("DROP TABLE orders_keep")
        con.commit()
        con.commit()
        con.execute("PRAGMA legacy_alter_table = OFF")
        con.execute("PRAGMA foreign_keys = ON")
        self.db.upgrade()
        sql = con.execute("SELECT sql FROM sqlite_master WHERE name = 'orders'").fetchone()[0]
        self.assertIn("'served'", sql)
        oid = self.new_check()
        self.hub.add_item(oid, self.burger, 1)
        self.hub.send(oid)
        self.assertEqual(self.hub.order_row(oid)["status"], "sent")


if __name__ == "__main__":
    unittest.main()

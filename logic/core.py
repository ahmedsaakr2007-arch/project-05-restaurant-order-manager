"""Shared base of the Ember logic tier: clock, lookups, stock maths and the check calculation.

Business rules (R1-R20) are enforced in the mixins that import this base:
 R1  A check can only be sent to the kitchen when it has at least one item.
 R2  A table can hold one open dine-in check at a time.
 R3  Items that are 86'd, switched off or out of stock cannot be added.
 R4  Required modifier groups must be chosen, and never more than the group's maximum.
 R5  Course 1 fires on send, later courses are held until a server fires them.
 R6  Kitchen flow is fired -> ready (bumped) -> served; a ticket cannot skip a step.
 R7  Firing an item takes its recipe ingredients out of stock and writes a stock move.
 R8  A discount above 20% needs a manager PIN and a reason; promo codes need their minimum total.
 R9  A service charge of 12% is added for dine-in parties of 6 or more.
 R10 Tax is 14% on the net bill plus service charge.
 R11 Payments can never exceed what is due; the check closes when it is fully paid.
 R12 Voiding a fired item needs a manager PIN and a reason and writes to the waste log.
 R13 Reservations: opening hours 12:00-23:00, party fits the table, no overlap within 100 minutes, 15 minutes grace then no-show.
 R14 Loyalty: 1 point per 10 spent, 100 points are worth 10 off, redemption is limited to the bill.
 R15 Happy hour 16:00-18:00 takes 20% off every drink automatically.
 R16 Tickets older than their longest prep time turn amber, older than 1.5x turn red.
 R17 Signing in clocks the person in; nobody works the floor without an open shift.
 R18 Stock below the par level is suggested on a purchase order, grouped by supplier.
 R19 Online orders: minimum 8.00, pick-up at least 15 minutes ahead, paid online.
 R20 A closed check frees the table into cleaning; a dirty table cannot be seated.
"""

from __future__ import annotations

from zoneinfo import ZoneInfo
from datetime import datetime, timedelta
from typing import Any, Callable

from data.database import Database
from logic.exceptions import ValidationError

TAX = 0.14
SERVICE = 0.12
SERVICE_MIN_GUESTS = 6
HAPPY_FROM, HAPPY_TO, HAPPY_OFF = 16, 18, 0.20
MANAGER_LIMIT = 20.0
POINTS_PER = 10.0
POINTS_VALUE = 10.0
POINTS_BLOCK = 100
ONLINE_MIN = 200.0  # Egyptian pounds: the demo trades in EGP
LEAD_MIN = 15
RES_LEN = 100
GRACE = 15
OPEN_H, CLOSE_H = 12, 23
VENUE_TZ = ZoneInfo("Africa/Cairo")
VENUE_TZ_LABEL = "Cairo time"
STATIONS = ("grill", "fry", "cold", "pastry", "bar", "pass")
FMT = "%Y-%m-%d %H:%M:%S"


def money(x: float) -> float:
    return round(float(x) + 1e-9, 2)


def parse(s: str) -> datetime:
    return datetime.strptime(s[:19], FMT)


class Core:
    def __init__(self, db: Database):
        self.db = db
        # The venue's clock, not the server's: Vercel runs in UTC, and a demo that
        # computes 'is this slot in the past?' in UTC offers times that have already
        # gone by for the guest standing in the restaurant.
        self.clock: Callable[[], datetime] = lambda: datetime.now(VENUE_TZ).replace(tzinfo=None)

    def now(self) -> datetime:
        return self.clock().replace(microsecond=0)

    def now_s(self) -> str:
        return self.now().strftime(FMT)

    def today(self) -> str:
        return self.now().strftime("%Y-%m-%d")

    def minutes_since(self, s: str | None) -> int:
        if not s:
            return 0
        return max(0, int((self.now() - parse(s)).total_seconds() // 60))

    def staff_row(self, sid: int | None) -> dict[str, Any]:
        r = self.db.row("SELECT * FROM staff WHERE id = ?", (sid,)) if sid else None
        if r is None:
            raise ValidationError("Staff member not found")
        return r

    def manager_from_pin(self, pin: Any) -> int:
        r = self.db.row("SELECT id FROM staff WHERE role = 'manager' AND active = 1 AND pin = ?", (str(pin or ""),))
        if r is None:
            raise ValidationError("A manager PIN is needed for this")
        return int(r["id"])

    def order_row(self, oid: int) -> dict[str, Any]:
        r = self.db.row("SELECT * FROM orders WHERE id = ?", (oid,))
        if r is None:
            raise ValidationError("Check not found")
        return r

    def open_order(self, oid: int) -> dict[str, Any]:
        r = self.order_row(oid)
        if r["status"] not in ("open", "sent", "served"):
            raise ValidationError("This check is already closed")
        return r

    def item_row(self, iid: int) -> dict[str, Any]:
        r = self.db.row("SELECT i.*, c.station, c.is_drink, c.name AS category FROM items i JOIN categories c ON c.id = i.category_id WHERE i.id = ?", (iid,))
        if r is None:
            raise ValidationError("Menu item not found")
        return r

    def portions(self, item_id: int) -> int:
        rows = self.db.rows("SELECT r.qty, g.stock FROM recipe_lines r JOIN ingredients g ON g.id = r.ingredient_id WHERE r.item_id = ?", (item_id,))
        if not rows:
            return 999
        return max(0, int(min(r["stock"] / r["qty"] for r in rows)))

    def is_available(self, item: dict[str, Any]) -> bool:
        return bool(item["active"]) and not item["eighty_six"] and self.portions(int(item["id"])) > 0

    def take_stock(self, item_id: int, qty: int, ref: str) -> None:
        for r in self.db.rows("SELECT ingredient_id, qty FROM recipe_lines WHERE item_id = ?", (item_id,)):
            use = r["qty"] * qty
            self.db.run("UPDATE ingredients SET stock = MAX(0, stock - ?) WHERE id = ?", (use, r["ingredient_id"]))
            self.db.insert("stock_moves", {"ingredient_id": r["ingredient_id"], "delta": -use, "reason": "sale", "ref": ref, "at": self.now_s()})

    def give_back_stock(self, item_id: int, qty: int, ref: str) -> None:
        for r in self.db.rows("SELECT ingredient_id, qty FROM recipe_lines WHERE item_id = ?", (item_id,)):
            back = r["qty"] * qty
            self.db.run("UPDATE ingredients SET stock = stock + ? WHERE id = ?", (back, r["ingredient_id"]))
            self.db.insert("stock_moves", {"ingredient_id": r["ingredient_id"], "delta": back, "reason": "return", "ref": ref, "at": self.now_s()})

    def lines(self, oid: int) -> list[dict[str, Any]]:
        rows = self.db.rows(
            "SELECT oi.*, c.is_drink, COALESCE((SELECT SUM(price) FROM order_item_mods m WHERE m.order_item_id = oi.id), 0) AS mod_total "
            "FROM order_items oi JOIN items i ON i.id = oi.item_id JOIN categories c ON c.id = i.category_id "
            "WHERE oi.order_id = ? ORDER BY oi.course, oi.id", (oid,))
        mods = self.db.rows("SELECT m.order_item_id, m.name, m.price FROM order_item_mods m JOIN order_items oi ON oi.id = m.order_item_id WHERE oi.order_id = ? ORDER BY m.id", (oid,))
        by: dict[int, list[dict[str, Any]]] = {}
        for m in mods:
            by.setdefault(int(m["order_item_id"]), []).append({"name": m["name"], "price": m["price"]})
        for r in rows:
            r["mods"] = by.get(int(r["id"]), [])
            r["unit"] = money(r["price"] + r["mod_total"])
            r["line"] = money(r["unit"] * r["qty"])
            hour = parse(r["added_at"]).hour
            r["happy"] = bool(r["is_drink"]) and HAPPY_FROM <= hour < HAPPY_TO and r["status"] != "void"
            r["happy_off"] = money(r["line"] * HAPPY_OFF) if r["happy"] else 0.0
        return rows

    def totals(self, oid: int) -> dict[str, Any]:
        o = self.order_row(oid)
        live = [r for r in self.lines(oid) if r["status"] != "void"]
        subtotal = money(sum(r["line"] for r in live))
        happy = money(sum(r["happy_off"] for r in live))
        promo_off = 0.0
        promo = self.db.row("SELECT * FROM promotions WHERE id = ?", (o["promo_id"],)) if o["promo_id"] else None
        if promo and subtotal >= promo["min_total"]:
            base = sum(r["line"] - r["happy_off"] for r in live if (r["is_drink"] or not promo["drinks_only"]))
            promo_off = money(base * promo["percent"] / 100)
        manual = money((subtotal - happy) * o["discount_pct"] / 100) if o["discount_pct"] else 0.0
        loyalty = money(min(o["redeemed_points"] // POINTS_BLOCK * POINTS_VALUE, subtotal - happy - promo_off - manual))
        net = money(subtotal - happy - promo_off - manual - loyalty)
        service = money(net * SERVICE) if (o["kind"] == "dine_in" and o["guests"] >= SERVICE_MIN_GUESTS) else 0.0
        tax = money((net + service) * TAX)
        total = money(net + service + tax)
        paid = money(self.db.value("SELECT SUM(amount) FROM payments WHERE order_id = ?", (oid,), 0.0))
        tips = money(self.db.value("SELECT SUM(tip) FROM payments WHERE order_id = ?", (oid,), 0.0))
        return {"subtotal": subtotal, "happy": happy, "promo": promo_off, "discount": manual, "loyalty": loyalty, "net": net, "service": service,
                "tax": tax, "total": total, "paid": paid, "due": money(max(0.0, total - paid)), "tips": tips,
                "promo_code": promo["code"] if promo else "", "items": sum(r["qty"] for r in live)}

    def detail(self, oid: int) -> dict[str, Any]:
        o = self.order_row(oid)
        o["lines"] = self.lines(oid)
        o["totals"] = self.totals(oid)
        o["payments"] = self.db.rows("SELECT p.*, s.name AS staff FROM payments p LEFT JOIN staff s ON s.id = p.staff_id WHERE p.order_id = ? ORDER BY p.id", (oid,))
        t = self.db.row("SELECT label, seats FROM tables WHERE id = ?", (o["table_id"],)) if o["table_id"] else None
        o["table"] = t["label"] if t else ""
        o["server"] = (self.db.row("SELECT name FROM staff WHERE id = ?", (o["server_id"],)) or {}).get("name", "") if o["server_id"] else ""
        c = self.db.row("SELECT id, name, phone, points, vip, allergies FROM customers WHERE id = ?", (o["customer_id"],)) if o["customer_id"] else None
        o["customer"] = c
        o["minutes"] = self.minutes_since(o["opened_at"])
        return o

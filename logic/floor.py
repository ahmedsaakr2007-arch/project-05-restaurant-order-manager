"""Floor mixin: tables, reservations and guests."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from logic.core import CLOSE_H, GRACE, OPEN_H, RES_LEN, Core, money, parse
from logic.exceptions import ValidationError
from logic.orders import OrdersMixin


def hm_minutes(hm: str) -> int:
    h, m = hm.split(":")[:2]
    return int(h) * 60 + int(m)


class FloorMixin(OrdersMixin):
    # ------------------------------------------------------------ floor plan
    def floor(self) -> dict[str, Any]:
        areas = self.db.rows("SELECT * FROM areas ORDER BY id")
        tables = self.db.rows("SELECT * FROM tables WHERE active = 1 ORDER BY id")
        orders = {r["table_id"]: r for r in self.db.rows("SELECT * FROM orders WHERE status = 'open' AND table_id IS NOT NULL AND kind = 'dine_in'")}
        soon = self.now() + timedelta(minutes=60)
        res = self.db.rows("SELECT * FROM reservations WHERE day = ? AND status = 'booked' AND table_id IS NOT NULL ORDER BY at", (self.today(),))
        by_res: dict[int, dict[str, Any]] = {}
        for r in res:
            at = parse(f"{r['day']} {r['at']}:00")
            if at <= soon and at >= self.now() - timedelta(minutes=GRACE + 30):
                by_res.setdefault(int(r["table_id"]), r)
        out = []
        for t in tables:
            o = orders.get(t["id"])
            t["order"] = None
            if t["cleaning"]:
                t["state"] = "dirty"
            elif o:
                tot = self.totals(int(o["id"]))
                st = {r["status"] for r in self.db.rows("SELECT status FROM order_items WHERE order_id = ? AND status != 'void'", (o["id"],))}
                state = "seated"
                if "ready" in st:
                    state = "ready"
                elif "fired" in st:
                    state = "cooking"
                elif st and st <= {"served"}:
                    state = "eating"
                elif "held" in st or "draft" in st:
                    state = "ordering"
                t["state"] = state
                srv = self.db.row("SELECT name, color FROM staff WHERE id = ?", (o["server_id"],)) if o["server_id"] else None
                t["order"] = {"id": o["id"], "code": o["code"], "guests": o["guests"], "total": tot["total"], "due": tot["due"], "minutes": self.minutes_since(o["opened_at"]),
                              "server": srv["name"] if srv else "", "server_color": srv["color"] if srv else "#8C8E9A", "paid": tot["paid"]}
            elif t["id"] in by_res:
                r = by_res[t["id"]]
                t["state"] = "reserved"
                t["reservation"] = {"id": r["id"], "name": r["guest_name"], "at": r["at"], "party": r["party"]}
            else:
                t["state"] = "free"
            out.append(t)
        counts = {k: sum(1 for t in out if t["state"] == k) for k in ("free", "seated", "ordering", "cooking", "ready", "eating", "reserved", "dirty")}
        return {"areas": areas, "tables": out, "counts": counts, "seats_total": sum(t["seats"] for t in out),
                "seats_used": sum(t["order"]["guests"] for t in out if t["order"])}

    def seat_walk_in(self, table_id: int, guests: int, server_id: int | None, customer_id: int | None = None) -> dict[str, Any]:
        oid = self.new_order("dine_in", table_id, server_id, guests, customer_id)
        return self.detail(oid)

    def set_cleaning(self, table_id: int, dirty: bool) -> dict[str, Any]:
        t = self.db.row("SELECT * FROM tables WHERE id = ?", (table_id,))
        if t is None:
            raise ValidationError("Table not found")
        if dirty and self.db.row("SELECT id FROM orders WHERE table_id = ? AND status = 'open'", (table_id,)):
            raise ValidationError("A guest is still at this table")
        self.db.update("tables", table_id, {"cleaning": 1 if dirty else 0})
        return {"id": table_id, "cleaning": dirty}

    def move_check(self, order_id: int, table_id: int) -> dict[str, Any]:
        o = self.open_order(order_id)
        if o["kind"] != "dine_in":
            raise ValidationError("Only dine-in checks can move tables")
        t = self.db.row("SELECT * FROM tables WHERE id = ? AND active = 1", (table_id,))
        if t is None:
            raise ValidationError("Table not found")
        if t["cleaning"]:
            raise ValidationError("This table is being cleaned")
        if self.db.row("SELECT id FROM orders WHERE table_id = ? AND status = 'open'", (table_id,)):
            raise ValidationError("This table already has an open check")
        if o["guests"] > t["seats"] + 2:
            raise ValidationError("Too many guests for this table")
        old = o["table_id"]
        self.db.update("orders", order_id, {"table_id": table_id})
        if old:
            self.db.update("tables", old, {"cleaning": 1})
        return self.detail(order_id)

    def add_table(self, area_id: int, label: str, seats: int, shape: str, x: int, y: int) -> dict[str, Any]:
        label = (label or "").strip()
        if not label:
            raise ValidationError("Give the table a name")
        if self.db.row("SELECT id FROM tables WHERE label = ?", (label,)):
            raise ValidationError("A table with this name already exists")
        if shape not in ("square", "round", "booth", "bar"):
            raise ValidationError("Unknown table shape")
        tid = self.db.insert("tables", {"area_id": area_id, "label": label, "seats": int(seats), "shape": shape, "x": int(x), "y": int(y), "w": 2 if shape == "booth" else 1, "h": 1})
        return {"id": tid}

    # ------------------------------------------------------------ reservations (R13)
    def _table_free(self, table_id: int, day: str, at: str, skip: int | None = None) -> bool:
        start = hm_minutes(at)
        for r in self.db.rows("SELECT id, at FROM reservations WHERE table_id = ? AND day = ? AND status IN ('booked','seated')", (table_id, day)):
            if r["id"] != skip and abs(hm_minutes(r["at"]) - start) < RES_LEN:
                return False
        return True

    def _pick_table(self, day: str, at: str, party: int, skip: int | None = None) -> int | None:
        best = None
        for t in self.db.rows("SELECT id, seats FROM tables WHERE active = 1 AND seats >= ? ORDER BY seats, id", (party,)):
            if self._table_free(int(t["id"]), day, at, skip):
                best = int(t["id"])
                break
        return best

    def slots(self, day: str, party: int) -> list[dict[str, Any]]:
        out = []
        now = self.now()
        for mins in range(OPEN_H * 60, (CLOSE_H - 1) * 60 + 1, 30):
            at = f"{mins // 60:02d}:{mins % 60:02d}"
            past = parse(f"{day} {at}:00") < now + timedelta(minutes=30)
            out.append({"at": at, "open": (not past) and self._pick_table(day, at, int(party)) is not None})
        return out

    def create_reservation(self, guest_name: str, phone: str, party: int, day: str, at: str, occasion: str = "", note: str = "", source: str = "phone",
                           table_id: int | None = None, customer_id: int | None = None) -> dict[str, Any]:
        guest_name, phone = (guest_name or "").strip(), (phone or "").strip()
        if len(guest_name) < 2:
            raise ValidationError("Please enter the guest name")
        party = int(party or 0)
        if not 1 <= party <= 20:
            raise ValidationError("Party size must be between 1 and 20")
        try:
            when = parse(f"{day} {at}:00")
        except ValueError:
            raise ValidationError("Pick a valid date and time")
        m = when.hour * 60 + when.minute
        if m < OPEN_H * 60 or m > (CLOSE_H - 1) * 60:
            raise ValidationError("We take bookings from 12:00 to 22:00")
        if when < self.now():
            raise ValidationError("That time has already passed")
        if phone:
            for r in self.db.rows("SELECT at FROM reservations WHERE phone = ? AND day = ? AND status = 'booked'", (phone, day)):
                if abs(hm_minutes(r["at"]) - m) < RES_LEN:
                    raise ValidationError("This guest already has a booking around that time")
        if table_id:
            t = self.db.row("SELECT * FROM tables WHERE id = ? AND active = 1", (table_id,))
            if t is None or t["seats"] < party:
                raise ValidationError("The party does not fit this table")
            if not self._table_free(int(table_id), day, at):
                raise ValidationError("This table is already booked at that time")
            tid: int | None = int(table_id)
        else:
            tid = self._pick_table(day, at, party)
            if tid is None:
                raise ValidationError("No table is free at that time for this party")
        if not customer_id and phone:
            c = self.db.row("SELECT id FROM customers WHERE phone = ?", (phone,))
            customer_id = int(c["id"]) if c else self.db.insert("customers", {"name": guest_name, "phone": phone})
        rid = self.db.insert("reservations", {"customer_id": customer_id, "guest_name": guest_name, "phone": phone, "party": party, "day": day, "at": at,
                                              "table_id": tid, "occasion": occasion, "note": (note or "")[:200], "source": source, "created_at": self.now_s()})
        return self.reservation(rid)

    def reservation(self, rid: int) -> dict[str, Any]:
        r = self.db.row("SELECT r.*, t.label AS table_label FROM reservations r LEFT JOIN tables t ON t.id = r.table_id WHERE r.id = ?", (rid,))
        if r is None:
            raise ValidationError("Reservation not found")
        return r

    def reservations(self, day: str = "", status: str = "") -> dict[str, Any]:
        day = day or self.today()
        rows = self.db.rows("SELECT r.*, t.label AS table_label, c.vip, c.visits, c.allergies FROM reservations r LEFT JOIN tables t ON t.id = r.table_id "
                            "LEFT JOIN customers c ON c.id = r.customer_id WHERE r.day = ? ORDER BY r.at, r.id", (day,))
        now = self.now()
        for r in rows:
            late = parse(f"{r['day']} {r['at']}:00") + timedelta(minutes=GRACE)
            r["late"] = r["status"] == "booked" and now > late
            r["in_min"] = int((parse(f"{r['day']} {r['at']}:00") - now).total_seconds() // 60)
        if status:
            rows = [r for r in rows if r["status"] == status]
        live = [r for r in rows if r["status"] in ("booked", "seated")]
        return {"day": day, "rows": rows, "covers": sum(r["party"] for r in live), "count": len(live), "no_shows": sum(1 for r in rows if r["status"] == "no_show")}

    def set_reservation(self, rid: int, status: str) -> dict[str, Any]:
        r = self.reservation(rid)
        if status not in ("cancelled", "no_show", "booked"):
            raise ValidationError("Unknown status")
        if r["status"] in ("seated", "done"):
            raise ValidationError("This guest has already been seated")
        if status == "no_show" and self.now() < parse(f"{r['day']} {r['at']}:00") + timedelta(minutes=GRACE):
            raise ValidationError("Wait for the 15 minute grace period before a no-show")
        self.db.update("reservations", rid, {"status": status})
        return self.reservation(rid)

    def seat_reservation(self, rid: int, server_id: int | None, table_id: int | None = None) -> dict[str, Any]:
        r = self.reservation(rid)
        if r["status"] != "booked":
            raise ValidationError("Only a booked reservation can be seated")
        if r["day"] != self.today():
            raise ValidationError("Only today's reservations can be seated")
        tid = int(table_id or r["table_id"] or 0)
        if not tid:
            raise ValidationError("Pick a table")
        oid = self.new_order("dine_in", tid, server_id, r["party"], r["customer_id"], r["guest_name"], rid)
        return self.detail(oid)

    # ------------------------------------------------------------ guests
    def guests_list(self, q: str = "") -> list[dict[str, Any]]:
        rows = self.db.rows("SELECT * FROM customers WHERE (? = '' OR name LIKE ? OR phone LIKE ?) ORDER BY vip DESC, visits DESC, name LIMIT 200", (q, f"%{q}%", f"%{q}%"))
        for r in rows:
            r["spent"] = money(self.db.value("SELECT COALESCE(SUM(p.amount), 0) FROM payments p JOIN orders o ON o.id = p.order_id WHERE o.customer_id = ?", (r["id"],), 0.0))
            r["tier"] = "Gold" if r["points"] >= 400 else "Silver" if r["points"] >= 150 else "Member"
        return rows

    def guest(self, cid: int) -> dict[str, Any]:
        c = self.db.row("SELECT * FROM customers WHERE id = ?", (cid,))
        if c is None:
            raise ValidationError("Guest not found")
        c["orders"] = self.orders("", "", "", 500)
        c["orders"] = [o for o in c["orders"] if o["customer"] == c["name"]][:12]
        c["favorites"] = self.db.rows("SELECT oi.name, SUM(oi.qty) AS qty FROM order_items oi JOIN orders o ON o.id = oi.order_id WHERE o.customer_id = ? AND oi.status != 'void' GROUP BY oi.name ORDER BY qty DESC LIMIT 5", (cid,))
        c["reservations"] = self.db.rows("SELECT day, at, party, status FROM reservations WHERE customer_id = ? ORDER BY day DESC LIMIT 6", (cid,))
        c["spent"] = money(self.db.value("SELECT COALESCE(SUM(p.amount), 0) FROM payments p JOIN orders o ON o.id = p.order_id WHERE o.customer_id = ?", (cid,), 0.0))
        c["tier"] = "Gold" if c["points"] >= 400 else "Silver" if c["points"] >= 150 else "Member"
        return c

    def add_guest(self, name: str, phone: str, email: str = "", allergies: str = "", notes: str = "") -> dict[str, Any]:
        name, phone = (name or "").strip(), (phone or "").strip()
        if len(name) < 2 or len(phone) < 7:
            raise ValidationError("Name and phone are needed")
        if self.db.row("SELECT id FROM customers WHERE phone = ?", (phone,)):
            raise ValidationError("A guest with this phone already exists")
        cid = self.db.insert("customers", {"name": name, "phone": phone, "email": email, "allergies": allergies, "notes": notes})
        return self.guest(cid)

    def update_guest(self, cid: int, vip: bool | None = None, allergies: str | None = None, notes: str | None = None) -> dict[str, Any]:
        self.guest(cid)
        vals: dict[str, Any] = {}
        if vip is not None:
            vals["vip"] = 1 if vip else 0
        if allergies is not None:
            vals["allergies"] = allergies.strip()[:120]
        if notes is not None:
            vals["notes"] = notes.strip()[:200]
        self.db.update("customers", cid, vals)
        return self.guest(cid)

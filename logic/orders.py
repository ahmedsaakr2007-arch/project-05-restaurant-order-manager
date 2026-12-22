"""Orders mixin: sign-in, menu, checks, kitchen flow, payments."""

from __future__ import annotations

import random

from datetime import timedelta
from typing import Any

from logic.core import (Core, GRACE, LEAD_MIN, MANAGER_LIMIT, ONLINE_MIN, POINTS_BLOCK, POINTS_PER, POINTS_VALUE, STATIONS, money, parse)
from logic.exceptions import ValidationError


class OrdersMixin(Core):
    def staff_list(self) -> list[dict[str, Any]]:
        rows = self.db.rows("SELECT id, name, role, station, color FROM staff WHERE active = 1 ORDER BY CASE role WHEN 'manager' THEN 0 WHEN 'server' THEN 1 WHEN 'host' THEN 2 ELSE 3 END, name")
        on = {r["staff_id"] for r in self.db.rows("SELECT staff_id FROM shifts WHERE clock_out IS NULL")}
        for r in rows:
            r["on_shift"] = r["id"] in on
        return rows

    def sign_in(self, staff_id: int, pin: Any) -> dict[str, Any]:
        s = self.staff_row(staff_id)
        if not s["active"] or str(pin or "") != s["pin"]:
            raise ValidationError("Wrong PIN")
        if self.db.row("SELECT id FROM shifts WHERE staff_id = ? AND clock_out IS NULL", (staff_id,)) is None:
            self.db.insert("shifts", {"staff_id": staff_id, "clock_in": self.now_s()})
        return {"id": s["id"], "name": s["name"], "role": s["role"], "station": s["station"], "color": s["color"]}

    def clock_out(self, staff_id: int) -> dict[str, Any]:
        sh = self.db.row("SELECT * FROM shifts WHERE staff_id = ? AND clock_out IS NULL", (staff_id,))
        if sh is None:
            raise ValidationError("No open shift to close")
        busy = self.db.value("SELECT COUNT(*) FROM orders WHERE status IN ('open','sent','served') AND server_id = ? AND kind = 'dine_in' -- global", (staff_id,))
        if busy:
            raise ValidationError("Hand over your open checks before clocking out")
        self.db.update("shifts", sh["id"], {"clock_out": self.now_s()})
        return {"hours": round(self.minutes_since(sh["clock_in"]) / 60, 2)}

    def start_break(self, staff_id: int, minutes: int) -> dict[str, Any]:
        sh = self.db.row("SELECT * FROM shifts WHERE staff_id = ? AND clock_out IS NULL", (staff_id,))
        if sh is None:
            raise ValidationError("Clock in first")
        self.db.update("shifts", sh["id"], {"break_min": sh["break_min"] + max(0, min(int(minutes or 0), 60))})
        return {"break_min": sh["break_min"] + int(minutes or 0)}

    def hand_over(self, order_id: int, to_staff: int) -> dict[str, Any]:
        self.open_order(order_id)
        s = self.staff_row(to_staff)
        if s["role"] not in ("server", "manager"):
            raise ValidationError("Only servers and managers can take a check")
        if self.db.row("SELECT id FROM shifts WHERE staff_id = ? AND clock_out IS NULL", (to_staff,)) is None:
            raise ValidationError("That person is not clocked in")
        self.db.update("orders", order_id, {"server_id": to_staff})
        return self.detail(order_id)

    def menu(self, include_hidden: bool = False) -> dict[str, Any]:
        cats = self.db.rows("SELECT * FROM categories ORDER BY sort, id")
        items = self.db.rows("SELECT * FROM items ORDER BY category_id, name")
        groups = self.db.rows("SELECT * FROM modifier_groups ORDER BY id")
        mods = self.db.rows("SELECT * FROM modifiers ORDER BY id")
        gm: dict[int, list[dict[str, Any]]] = {}
        for m in mods:
            gm.setdefault(int(m["group_id"]), []).append(m)
        ig: dict[int, list[dict[str, Any]]] = {}
        for g in groups:
            g["options"] = gm.get(int(g["id"]), [])
            ig.setdefault(int(g["item_id"]), []).append(g)
        out = []
        for it in items:
            it["portions"] = self.portions(int(it["id"]))
            it["available"] = self.is_available(it)
            it["groups"] = ig.get(int(it["id"]), [])
            if include_hidden or it["active"]:
                out.append(it)
        return {"categories": cats, "items": out}

    def new_order(self, kind: str, table_id: int | None, server_id: int | None, guests: int = 1, customer_id: int | None = None,
                  guest_name: str = "", reservation_id: int | None = None, pickup_at: str | None = None, source: str = "pos", note: str = "") -> int:
        if kind not in ("dine_in", "takeout", "delivery", "online"):
            raise ValidationError("Unknown order type")
        guests = int(guests or 1)
        if not 1 <= guests <= 20:
            raise ValidationError("Guests must be between 1 and 20")
        if kind == "dine_in":
            t = self.db.row("SELECT * FROM tables WHERE id = ? AND active = 1", (table_id,)) if table_id else None
            if t is None:
                raise ValidationError("Pick a table for a dine-in check")
            if t["cleaning"]:
                raise ValidationError("This table is being cleaned")
            if self.db.row("SELECT id FROM orders WHERE table_id = ? AND status IN ('open','sent','served') -- global", (table_id,)):
                raise ValidationError("This table already has an open check")
            if guests > t["seats"] + 2:
                raise ValidationError("Too many guests for this table")
        else:
            table_id = table_id if (source == "qr" and table_id) else None
        if server_id is not None:
            self.staff_row(server_id)
        oid = self.db.insert("orders", {"code": "TMP", "kind": kind, "table_id": table_id, "server_id": server_id, "customer_id": customer_id,
                                        "reservation_id": reservation_id, "guest_name": guest_name.strip(), "guests": guests, "opened_at": self.now_s(),
                                        "pickup_at": pickup_at, "source": source, "note": note})
        # Two instances of this demo seed their own database, so a code made only
        # from the row id can repeat across them. A two-character suffix keeps
        # codes distinct between instances as well as within one.
        suffix = "".join(random.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(2))
        self.db.update("orders", oid, {"code": f"E-{1000 + oid}{suffix}"})
        if reservation_id:
            self.db.update("reservations", reservation_id, {"status": "seated"})
        return oid

    def _check_mods(self, item_id: int, mod_ids: list[int]) -> list[dict[str, Any]]:
        groups = self.db.rows("SELECT * FROM modifier_groups WHERE item_id = ?", (item_id,))
        chosen: list[dict[str, Any]] = []
        for mid in mod_ids:
            m = self.db.row("SELECT m.*, g.item_id FROM modifiers m JOIN modifier_groups g ON g.id = m.group_id WHERE m.id = ?", (mid,))
            if m is None or m["item_id"] != item_id:
                raise ValidationError("That option does not belong to this item")
            chosen.append(m)
        for g in groups:
            n = sum(1 for m in chosen if m["group_id"] == g["id"])
            if g["required"] and n == 0:
                raise ValidationError("Choose a required option first")
            if n > g["max_pick"]:
                raise ValidationError("Too many options chosen in one group")
        return chosen

    def add_item(self, order_id: int, item_id: int, qty: int = 1, mod_ids: list[int] | None = None, note: str = "", seat: int = 0, course: int | None = None) -> dict[str, Any]:
        o = self.open_order(order_id)
        it = self.item_row(item_id)
        qty = int(qty or 1)
        if not 1 <= qty <= 50:
            raise ValidationError("Quantity must be between 1 and 50")
        if not it["active"]:
            raise ValidationError("This item is not on the menu")
        if it["eighty_six"]:
            raise ValidationError("This item is 86'd for today")
        have = self.db.value("SELECT SUM(qty) FROM order_items WHERE order_id = ? AND item_id = ? AND status = 'draft'", (order_id, item_id), 0)
        if self.portions(item_id) < qty + have:
            raise ValidationError("Not enough stock for that many")
        chosen = self._check_mods(item_id, mod_ids or [])
        crs = int(course or it["course"])
        if not 1 <= crs <= 3:
            raise ValidationError("Course must be 1, 2 or 3")
        if o["kind"] != "dine_in":
            crs = 1
        oi = self.db.insert("order_items", {"order_id": order_id, "item_id": item_id, "name": it["name"], "price": it["price"], "qty": qty, "course": crs,
                                            "seat": int(seat or 0), "station": it["station"], "status": "draft", "note": (note or "").strip()[:140], "added_at": self.now_s()})
        for m in chosen:
            self.db.insert("order_item_mods", {"order_item_id": oi, "name": m["name"], "price": m["price"]})
        self._sync_status(order_id)
        return self.detail(order_id)

    def change_line(self, line_id: int, qty: int | None = None, note: str | None = None, course: int | None = None, seat: int | None = None) -> dict[str, Any]:
        li = self.db.row("SELECT * FROM order_items WHERE id = ?", (line_id,))
        if li is None:
            raise ValidationError("Line not found")
        self.open_order(li["order_id"])
        if li["status"] != "draft" and (qty is not None or course is not None):
            raise ValidationError("A sent item cannot be edited, void it instead")
        vals: dict[str, Any] = {}
        if qty is not None:
            if not 1 <= int(qty) <= 50:
                raise ValidationError("Quantity must be between 1 and 50")
            if int(qty) > li["qty"] and self.portions(li["item_id"]) < int(qty) - li["qty"]:
                raise ValidationError("Not enough stock for that many")
            vals["qty"] = int(qty)
        if note is not None:
            vals["note"] = note.strip()[:140]
        if course is not None:
            if not 1 <= int(course) <= 3:
                raise ValidationError("Course must be 1, 2 or 3")
            vals["course"] = int(course)
        if seat is not None:
            vals["seat"] = int(seat)
        self.db.update("order_items", line_id, vals)
        return self.detail(li["order_id"])

    def remove_line(self, line_id: int, reason: str = "", manager_pin: Any = None, staff_id: int | None = None) -> dict[str, Any]:
        li = self.db.row("SELECT * FROM order_items WHERE id = ?", (line_id,))
        if li is None:
            raise ValidationError("Line not found")
        self.open_order(li["order_id"])
        if li["status"] == "draft":
            self.db.run("DELETE FROM order_items WHERE id = ?", (line_id,))
            self._sync_status(li["order_id"])
            return self.detail(li["order_id"])
        if li["status"] == "void":
            raise ValidationError("This item is already void")
        if not (reason or "").strip():
            raise ValidationError("A reason is required to void a sent item")
        approver = self.manager_from_pin(manager_pin)
        amount = self.lines(li["order_id"])
        value = next((r["line"] for r in amount if r["id"] == line_id), 0.0)
        if li["status"] in ("fired", "ready", "served"):
            it = self.item_row(li["item_id"])
            self.db.insert("waste_log", {"item_id": li["item_id"], "qty": li["qty"], "reason": reason.strip(), "cost": money(it["cost"] * li["qty"]), "staff_id": staff_id, "at": self.now_s()})
        self.db.update("order_items", line_id, {"status": "void"})
        self.db.insert("voids", {"order_id": li["order_id"], "order_item_id": line_id, "amount": value, "reason": reason.strip(), "staff_id": staff_id, "approved_by": approver, "at": self.now_s()})
        self._sync_status(li["order_id"])
        return self.detail(li["order_id"])

    def set_guests(self, order_id: int, guests: int) -> dict[str, Any]:
        self.open_order(order_id)
        if not 1 <= int(guests) <= 20:
            raise ValidationError("Guests must be between 1 and 20")
        self.db.update("orders", order_id, {"guests": int(guests)})
        return self.detail(order_id)

    def set_note(self, order_id: int, note: str) -> dict[str, Any]:
        self.open_order(order_id)
        self.db.update("orders", order_id, {"note": (note or "").strip()[:200]})
        return self.detail(order_id)

    def _fire(self, li: dict[str, Any]) -> None:
        self.take_stock(li["item_id"], li["qty"], f"order {li['order_id']}")
        self.db.update("order_items", li["id"], {"status": "fired", "fired_at": self.now_s()})

    def sync_live_statuses(self) -> None:
        """Bring every live check's own state in line with its items. Runs at start-up."""
        for r in self.db.rows("SELECT id FROM orders WHERE status IN ('open','sent','served')"):
            self._sync_status(int(r["id"]))

    def _sync_status(self, order_id: int) -> None:
        """Keep the check's own state in step with its items: open, sent, served.

        Nothing on the check has gone to the kitchen yet - open. Some items are
        with the kitchen or on the table - sent. Every item has been served -
        served. A paid or void check is left alone.
        """
        o = self.order_row(order_id)
        if o["status"] in ("paid", "void"):
            return
        st = [r["status"] for r in self.db.rows("SELECT status FROM order_items WHERE order_id = ? AND status != 'void'", (order_id,))]
        if not st or all(s == "draft" for s in st):
            new = "open"
        elif all(s == "served" for s in st):
            new = "served"
        else:
            new = "sent"
        if new != o["status"]:
            self.db.update("orders", order_id, {"status": new})

    def send(self, order_id: int) -> dict[str, Any]:
        self.open_order(order_id)
        drafts = self.db.rows("SELECT * FROM order_items WHERE order_id = ? AND status = 'draft' ORDER BY course, id", (order_id,))
        if not drafts:
            raise ValidationError("Add at least one item before sending")
        for li in drafts:
            if self.portions(li["item_id"]) < li["qty"]:
                raise ValidationError("An item ran out of stock, remove it and try again")
        first = min(li["course"] for li in drafts)
        fired_any = bool(self.db.row("SELECT id FROM order_items WHERE order_id = ? AND status IN ('fired','ready','served')", (order_id,)))
        for li in drafts:
            if li["course"] == first or li["course"] == 1 or (fired_any and li["course"] <= 1):
                self._fire(li)
            else:
                self.db.update("order_items", li["id"], {"status": "held"})
        self._sync_status(order_id)
        return self.detail(order_id)

    def fire_course(self, order_id: int, course: int) -> dict[str, Any]:
        self.open_order(order_id)
        held = self.db.rows("SELECT * FROM order_items WHERE order_id = ? AND course = ? AND status IN ('held','draft')", (order_id, int(course)))
        if not held:
            raise ValidationError("Nothing is waiting in that course")
        for li in held:
            if self.portions(li["item_id"]) < li["qty"]:
                raise ValidationError("An item ran out of stock, remove it and try again")
            self._fire(li)
        self._sync_status(order_id)
        return self.detail(order_id)

    def bump(self, line_ids: list[int]) -> dict[str, Any]:
        n = 0
        for lid in line_ids:
            li = self.db.row("SELECT * FROM order_items WHERE id = ?", (lid,))
            if li is None:
                raise ValidationError("Line not found")
            if li["status"] != "fired":
                raise ValidationError("Only items being cooked can be bumped")
            self.db.update("order_items", lid, {"status": "ready", "ready_at": self.now_s()})
            self._sync_status(int(li["order_id"]))
            n += 1
        return {"bumped": n}

    def recall(self, line_id: int) -> dict[str, Any]:
        li = self.db.row("SELECT * FROM order_items WHERE id = ?", (line_id,))
        if li is None or li["status"] != "ready":
            raise ValidationError("Only a ready item can be recalled")
        self.db.update("order_items", line_id, {"status": "fired", "ready_at": None})
        return {"ok": True}

    def serve(self, line_ids: list[int]) -> dict[str, Any]:
        n = 0
        for lid in line_ids:
            li = self.db.row("SELECT * FROM order_items WHERE id = ?", (lid,))
            if li is None:
                raise ValidationError("Line not found")
            if li["status"] != "ready":
                raise ValidationError("Only ready items can be served")
            self.db.update("order_items", lid, {"status": "served", "served_at": self.now_s()})
            self._sync_status(int(li["order_id"]))
            n += 1
        return {"served": n}

    def serve_order(self, order_id: int) -> dict[str, Any]:
        ids = [r["id"] for r in self.db.rows("SELECT id FROM order_items WHERE order_id = ? AND status = 'ready'", (order_id,))]
        if not ids:
            raise ValidationError("Nothing is ready for this check")
        return self.serve(ids)

    def kds(self, station: str = "") -> dict[str, Any]:
        rows = self.db.rows(
            "SELECT oi.*, o.code, o.kind, o.guests, o.note AS order_note, o.guest_name, o.opened_at, t.label AS table_label, i.prep_min, s.name AS server "
            "FROM order_items oi JOIN orders o ON o.id = oi.order_id JOIN items i ON i.id = oi.item_id "
            "LEFT JOIN tables t ON t.id = o.table_id LEFT JOIN staff s ON s.id = o.server_id "
            "WHERE o.status IN ('open','sent','served') AND oi.status IN ('fired','held','ready') ORDER BY oi.fired_at, oi.id")
        mods = self.db.rows("SELECT order_item_id, name FROM order_item_mods")
        mm: dict[int, list[str]] = {}
        for m in mods:
            mm.setdefault(int(m["order_item_id"]), []).append(m["name"])
        pay = {r["order_id"]: r["p"] for r in self.db.rows("SELECT order_id, SUM(amount) AS p FROM payments GROUP BY order_id")}
        tickets: dict[int, dict[str, Any]] = {}
        counts: dict[str, int] = {}
        for r in rows:
            if station and r["station"] != station:
                continue
            tk = tickets.setdefault(int(r["order_id"]), {
                "order_id": r["order_id"], "code": r["code"], "kind": r["kind"], "table": r["table_label"] or "", "guest": r["guest_name"], "guests": r["guests"],
                "server": r["server"] or "", "note": r["order_note"], "first": None, "items": [], "paid": bool(pay.get(r["order_id"])), "max_prep": 0})
            r["mods"] = mm.get(int(r["id"]), [])
            tk["items"].append(r)
            if r["status"] == "fired" and r["fired_at"]:
                tk["first"] = r["fired_at"] if tk["first"] is None or r["fired_at"] < tk["first"] else tk["first"]
            if r["status"] == "fired":
                tk["max_prep"] = max(tk["max_prep"], r["prep_min"])
                counts[r["name"]] = counts.get(r["name"], 0) + r["qty"]
        out = []
        for tk in tickets.values():
            tk["age"] = self.minutes_since(tk["first"]) if tk["first"] else 0
            prep = tk["max_prep"] or 8
            tk["tone"] = "late" if tk["age"] >= prep * 1.5 else "warn" if tk["age"] >= prep else "ok"
            active = [i for i in tk["items"] if i["status"] in ("fired", "ready")]
            if not active:
                continue
            tk["done"] = all(i["status"] == "ready" for i in active)
            tk["partial"] = any(i["status"] == "ready" for i in active) and not tk["done"]
            tk["held_count"] = sum(1 for i in tk["items"] if i["status"] == "held")
            out.append(tk)
        out.sort(key=lambda t: (t["done"], t["first"] or ""))
        eighty = self.db.rows("SELECT id, name FROM items WHERE eighty_six = 1 ORDER BY name")
        return {"tickets": out, "counts": sorted(({"name": k, "qty": v} for k, v in counts.items()), key=lambda x: -x["qty"]), "eighty_six": eighty,
                "stations": list(STATIONS)}

    def expo(self) -> dict[str, Any]:
        rows = self.db.rows(
            "SELECT oi.id, oi.order_id, oi.name, oi.qty, oi.seat, oi.course, oi.ready_at, o.code, o.kind, o.guest_name, t.label AS table_label, s.name AS server "
            "FROM order_items oi JOIN orders o ON o.id = oi.order_id LEFT JOIN tables t ON t.id = o.table_id LEFT JOIN staff s ON s.id = o.server_id "
            "WHERE o.status IN ('open','sent','served') AND oi.status = 'ready' ORDER BY oi.ready_at")
        groups: dict[int, dict[str, Any]] = {}
        for r in rows:
            g = groups.setdefault(int(r["order_id"]), {"order_id": r["order_id"], "code": r["code"], "kind": r["kind"], "table": r["table_label"] or "",
                                                       "guest": r["guest_name"], "server": r["server"] or "", "since": r["ready_at"], "items": []})
            g["items"].append(r)
        runs = list(groups.values())
        for g in runs:
            g["wait"] = self.minutes_since(g["since"])
            g["cooking"] = self.db.value("SELECT COUNT(*) FROM order_items WHERE order_id = ? AND status = 'fired'", (g["order_id"],))
        runs.sort(key=lambda g: -g["wait"])
        return {"runs": runs}

    def toggle_86(self, item_id: int, on: bool | None = None) -> dict[str, Any]:
        it = self.item_row(item_id)
        v = (not it["eighty_six"]) if on is None else bool(on)
        self.db.update("items", item_id, {"eighty_six": 1 if v else 0})
        return {"id": item_id, "eighty_six": v}

    def apply_promo(self, order_id: int, code: str) -> dict[str, Any]:
        self.open_order(order_id)
        code = (code or "").strip().upper()
        if not code:
            self.db.update("orders", order_id, {"promo_id": None})
            return self.detail(order_id)
        p = self.db.row("SELECT * FROM promotions WHERE code = ?", (code,))
        if p is None or not p["active"]:
            raise ValidationError("This promo code is not valid")
        if self.totals(order_id)["subtotal"] < p["min_total"]:
            raise ValidationError("The bill is below the minimum for this code")
        self.db.update("orders", order_id, {"promo_id": p["id"], "discount_pct": 0, "discount_reason": ""})
        self.db.run("UPDATE promotions SET uses = uses + 1 WHERE id = ?", (p["id"],))
        return self.detail(order_id)

    def apply_discount(self, order_id: int, percent: float, reason: str, manager_pin: Any = None) -> dict[str, Any]:
        self.open_order(order_id)
        pct = float(percent or 0)
        if not 0 <= pct <= 100:
            raise ValidationError("A discount is between 0 and 100 percent")
        if pct > 0 and not (reason or "").strip():
            raise ValidationError("Write a reason for the discount")
        if pct > MANAGER_LIMIT:
            self.manager_from_pin(manager_pin)
        self.db.update("orders", order_id, {"discount_pct": pct, "discount_reason": (reason or "").strip(), "promo_id": None})
        return self.detail(order_id)

    def attach_customer(self, order_id: int, customer_id: int | None) -> dict[str, Any]:
        self.open_order(order_id)
        if customer_id and self.db.row("SELECT id FROM customers WHERE id = ?", (customer_id,)) is None:
            raise ValidationError("Guest not found")
        self.db.update("orders", order_id, {"customer_id": customer_id, "redeemed_points": 0})
        return self.detail(order_id)

    def redeem_points(self, order_id: int, points: int) -> dict[str, Any]:
        o = self.open_order(order_id)
        if not o["customer_id"]:
            raise ValidationError("Attach a guest to redeem points")
        c = self.db.row("SELECT points FROM customers WHERE id = ?", (o["customer_id"],))
        pts = int(points or 0) // POINTS_BLOCK * POINTS_BLOCK
        if c is None or pts > c["points"]:
            raise ValidationError("The guest does not have that many points")
        if pts and POINTS_VALUE * pts / POINTS_BLOCK > self.totals(order_id)["subtotal"]:
            raise ValidationError("Points cannot be worth more than the bill")
        self.db.update("orders", order_id, {"redeemed_points": pts})
        return self.detail(order_id)

    def pay(self, order_id: int, method: str, amount: float | None, tip: float = 0, staff_id: int | None = None, seat: int = 0) -> dict[str, Any]:
        o = self.open_order(order_id)
        if method not in ("card", "cash", "wallet", "gift"):
            raise ValidationError("Unknown payment method")
        if self.db.row("SELECT id FROM order_items WHERE order_id = ? AND status = 'draft'", (order_id,)):
            raise ValidationError("Send the new items to the kitchen before paying")
        t = self.totals(order_id)
        if t["items"] == 0:
            raise ValidationError("There is nothing to pay on this check")
        amt = money(t["due"] if amount in (None, "") else float(amount))
        tip = money(float(tip or 0))
        if amt <= 0:
            raise ValidationError("Enter an amount to pay")
        if amt > t["due"] + 0.004:
            raise ValidationError("A payment cannot be more than what is due")
        if tip < 0 or tip > t["total"] * 1.0:
            raise ValidationError("The tip looks wrong")
        self.db.insert("payments", {"order_id": order_id, "method": method, "amount": amt, "tip": tip, "at": self.now_s(), "staff_id": staff_id or o["server_id"], "seat": int(seat or 0)})
        if self.totals(order_id)["due"] <= 0.004:
            self._close(order_id)
        return self.detail(order_id)

    def _close(self, order_id: int) -> None:
        o = self.order_row(order_id)
        t = self.totals(order_id)
        self.db.update("orders", order_id, {"status": "paid", "closed_at": self.now_s()})
        self.db.run("UPDATE order_items SET paid = 1 WHERE order_id = ?", (order_id,))
        self.db.run("UPDATE order_items SET status = 'served', served_at = COALESCE(served_at, ?) WHERE order_id = ? AND status = 'ready'", (self.now_s(), order_id))
        if o["table_id"] and o["kind"] == "dine_in":
            self.db.update("tables", o["table_id"], {"cleaning": 1})
        if o["reservation_id"]:
            self.db.update("reservations", o["reservation_id"], {"status": "done"})
        if o["customer_id"]:
            earned = int(t["net"] // POINTS_PER)
            self.db.run("UPDATE customers SET points = MAX(0, points - ? + ?), visits = visits + 1 WHERE id = ?", (o["redeemed_points"], earned, o["customer_id"]))

    def split_plan(self, order_id: int, ways: int) -> dict[str, Any]:
        self.open_order(order_id)
        ways = int(ways or 0)
        if not 2 <= ways <= 12:
            raise ValidationError("Split between 2 and 12 guests")
        due = self.totals(order_id)["due"]
        base = money(due / ways)
        parts = [base] * ways
        parts[-1] = money(due - base * (ways - 1))
        return {"parts": parts, "due": due}

    def void_order(self, order_id: int, reason: str, manager_pin: Any, staff_id: int | None = None) -> dict[str, Any]:
        o = self.open_order(order_id)
        if not (reason or "").strip():
            raise ValidationError("A reason is required to void a check")
        approver = self.manager_from_pin(manager_pin)
        if self.db.value("SELECT COUNT(*) FROM payments WHERE order_id = ?", (order_id,)):
            raise ValidationError("A check with payments cannot be voided")
        total = self.totals(order_id)["total"]
        for li in self.db.rows("SELECT * FROM order_items WHERE order_id = ? AND status IN ('fired','ready','served')", (order_id,)):
            it = self.item_row(li["item_id"])
            self.db.insert("waste_log", {"item_id": li["item_id"], "qty": li["qty"], "reason": reason.strip(), "cost": money(it["cost"] * li["qty"]), "staff_id": staff_id, "at": self.now_s()})
        self.db.run("UPDATE order_items SET status = 'void' WHERE order_id = ?", (order_id,))
        self.db.update("orders", order_id, {"status": "void", "closed_at": self.now_s()})
        self.db.insert("voids", {"order_id": order_id, "amount": total, "reason": reason.strip(), "staff_id": staff_id, "approved_by": approver, "at": self.now_s()})
        if o["table_id"]:
            self.db.update("tables", o["table_id"], {"cleaning": 0})
        if o["reservation_id"]:
            self.db.update("reservations", o["reservation_id"], {"status": "booked"})
        return {"voided": order_id}

    def orders(self, status: str = "", q: str = "", day: str = "", limit: int = 120) -> list[dict[str, Any]]:
        where, args = ["1=1"], []
        if status:
            where.append("o.status = ?"); args.append(status)
        if day:
            where.append("substr(o.opened_at, 1, 10) = ?"); args.append(day)
        if q:
            where.append("(o.code LIKE ? OR o.guest_name LIKE ? OR t.label LIKE ? OR c.name LIKE ?)"); args += [f"%{q}%"] * 4
        rows = self.db.rows(
            "SELECT o.id, o.code, o.kind, o.status, o.opened_at, o.closed_at, o.guests, o.guest_name, t.label AS table_label, s.name AS server, c.name AS customer "
            "FROM orders o LEFT JOIN tables t ON t.id = o.table_id LEFT JOIN staff s ON s.id = o.server_id LEFT JOIN customers c ON c.id = o.customer_id "
            f"WHERE {' AND '.join(where)} ORDER BY o.opened_at DESC LIMIT ?", [*args, limit])
        for r in rows:
            t = self.totals(int(r["id"]))
            r["total"], r["due"], r["items"], r["tips"] = t["total"], t["due"], t["items"], t["tips"]
        return rows

    def my_checks(self, staff_id: int) -> list[dict[str, Any]]:
        rows = [r for r in self.orders("") if r["status"] in ("open", "sent", "served")]
        return [r for r in rows if r["server"] and self.order_row(int(r["id"]))["server_id"] == staff_id] if staff_id else rows

    def guest_quote(self, items: list[dict[str, Any]], promo: str = "", kind: str = "pickup") -> dict[str, Any]:
        """What this basket costs, computed by the same code that charges it.

        A throwaway order is built, totals() is read off it and it is deleted again,
        so a promo code is checked against the real promotions table and happy-hour
        discounts come out exactly as they will at checkout.
        """
        if not items:
            raise ValidationError("Your basket is empty")
        oid = self.new_order("online", None, None, 1, None, "", None, None, "web", "quote")
        try:
            for ln in items:
                self.add_item(oid, int(ln["item_id"]), int(ln.get("qty", 1)), [int(x) for x in ln.get("mods", [])], str(ln.get("note", "")))
            code = (promo or "").strip().upper()
            note = ""
            if code:
                p = self.db.row("SELECT * FROM promotions WHERE code = ?", (code,))
                if p is None or not p["active"]:
                    note = "That promo code is not valid"
                elif self.totals(oid)["subtotal"] < p["min_total"]:
                    note = "The order is below the minimum for this code"
                else:
                    self.db.update("orders", oid, {"promo_id": p["id"]})
            t = self.totals(oid)
            return {"subtotal": t["subtotal"], "happy": t["happy"], "promo": t["promo"], "discount": t["discount"],
                    "loyalty": t["loyalty"], "service": t["service"], "tax": t["tax"], "total": t["total"],
                    "promo_code": t["promo_code"], "promo_note": note, "minimum": ONLINE_MIN,
                    "short": money(max(0.0, ONLINE_MIN - t["subtotal"]))}
        finally:
            for r in self.db.rows("SELECT id FROM order_items WHERE order_id = ?", (oid,)):
                self.db.run("DELETE FROM order_item_mods WHERE order_item_id = ?", (r["id"],))
            self.db.run("DELETE FROM order_items WHERE order_id = ?", (oid,))
            self.db.run("DELETE FROM orders WHERE id = ?", (oid,))

    def guest_order(self, name: str, phone: str, kind: str, items: list[dict[str, Any]], pickup_minutes: int, promo: str = "", table_label: str = "",
                    method: str = "card", note: str = "") -> dict[str, Any]:
        name, phone = (name or "").strip(), (phone or "").strip()
        if len(name) < 2:
            raise ValidationError("Please enter your name")
        if len(phone) < 7:
            raise ValidationError("Please enter a phone number")
        if not items:
            raise ValidationError("Your basket is empty")
        qr = kind == "qr"
        tid = None
        if qr:
            t = self.db.row("SELECT id FROM tables WHERE label = ?", (table_label,))
            if t is None:
                raise ValidationError("Table not found")
            tid = int(t["id"])
        else:
            if int(pickup_minutes or 0) < LEAD_MIN:
                raise ValidationError("Pick-up must be at least 15 minutes from now")
        cust = self.db.row("SELECT id FROM customers WHERE phone = ?", (phone,))
        cid = int(cust["id"]) if cust else self.db.insert("customers", {"name": name, "phone": phone})
        pickup = None if qr else (self.now() + timedelta(minutes=int(pickup_minutes))).strftime("%Y-%m-%d %H:%M:%S")
        oid = self.new_order("online" if not qr else "online", tid, None, 1, cid, name, None, pickup, "qr" if qr else "web", note)
        try:
            for ln in items:
                self.add_item(oid, int(ln["item_id"]), int(ln.get("qty", 1)), [int(x) for x in ln.get("mods", [])], str(ln.get("note", "")))
            if promo:
                self.apply_promo(oid, promo)
            t = self.totals(oid)
            if t["subtotal"] < ONLINE_MIN:
                raise ValidationError("The minimum online order is E£ " + f"{ONLINE_MIN:,.0f}")
            self.send(oid)
            self.pay(oid, method if method in ("card", "wallet") else "card", None, 0, None)
        except Exception:
            self.db.run("DELETE FROM orders WHERE id = ? AND status IN ('open','sent','served')", (oid,))
            raise
        return self.order_status(self.order_row(oid)["code"])

    def order_status(self, code: str) -> dict[str, Any]:
        o = self.db.row("SELECT id FROM orders WHERE code = ?", (code.strip().upper(),))
        if o is None:
            raise ValidationError("Order not found")
        d = self.detail(int(o["id"]))
        lines = [r for r in d["lines"] if r["status"] != "void"]
        n = len(lines) or 1
        ready = sum(1 for r in lines if r["status"] in ("ready", "served"))
        cooking = sum(1 for r in lines if r["status"] == "fired")
        step = 4 if d["status"] == "paid" and ready == n else 3 if ready == n else 2 if cooking else 1
        eta = max([r["prep_min"] for r in self.db.rows("SELECT i.prep_min FROM order_items oi JOIN items i ON i.id = oi.item_id WHERE oi.order_id = ? AND oi.status = 'fired'", (d["id"],))] or [0])
        left = max(0, eta - self.minutes_since(d["opened_at"])) if cooking else 0
        return {"code": d["code"], "name": d["guest_name"], "kind": d["kind"], "status": d["status"], "step": step, "eta_min": left, "pickup_at": d["pickup_at"],
                "lines": [{"name": r["name"], "qty": r["qty"], "status": r["status"], "mods": r["mods"], "line": r["line"]} for r in lines],
                "totals": d["totals"], "table": d["table"], "feedback": self.db.row("SELECT rating, comment FROM feedback WHERE order_id = ?", (d["id"],))}

    def add_feedback(self, code: str, rating: int, comment: str = "") -> dict[str, Any]:
        o = self.db.row("SELECT id, customer_id, status FROM orders WHERE code = ?", (code.strip().upper(),))
        if o is None:
            raise ValidationError("Order not found")
        if o["status"] != "paid":
            raise ValidationError("You can rate an order once it is paid")
        if not 1 <= int(rating or 0) <= 5:
            raise ValidationError("Choose 1 to 5 stars")
        if self.db.row("SELECT id FROM feedback WHERE order_id = ?", (o["id"],)):
            raise ValidationError("This order has already been rated")
        self.db.insert("feedback", {"order_id": o["id"], "customer_id": o["customer_id"], "rating": int(rating), "comment": (comment or "").strip()[:300], "at": self.now_s()})
        return {"ok": True}

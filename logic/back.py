"""Back-office mixin: inventory, purchasing, menu admin, staff, promotions, reports and the dashboard."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from logic.core import money, parse
from logic.exceptions import ValidationError
from logic.floor import FloorMixin


class BackMixin(FloorMixin):
    # ------------------------------------------------------------ inventory (R7, R18)
    def inventory(self) -> list[dict[str, Any]]:
        since = (self.now() - timedelta(days=14)).strftime("%Y-%m-%d %H:%M:%S")
        use = {r["ingredient_id"]: -r["d"] for r in self.db.rows("SELECT ingredient_id, SUM(delta) AS d FROM stock_moves WHERE reason = 'sale' AND at >= ? GROUP BY ingredient_id", (since,))}
        rows = self.db.rows("SELECT g.*, s.name AS supplier FROM ingredients g LEFT JOIN suppliers s ON s.id = g.supplier_id ORDER BY g.name")
        for r in rows:
            daily = use.get(r["id"], 0.0) / 14
            r["daily"] = round(daily, 2)
            r["days_left"] = round(r["stock"] / daily, 1) if daily > 0 else None
            r["status"] = "out" if r["stock"] <= 0 else "low" if r["stock"] < r["par"] else "ok"
            r["value"] = money(r["stock"] * r["unit_cost"])
        return rows

    def adjust_stock(self, ingredient_id: int, delta: float, reason: str) -> dict[str, Any]:
        g = self.db.row("SELECT * FROM ingredients WHERE id = ?", (ingredient_id,))
        if g is None:
            raise ValidationError("Ingredient not found")
        d = float(delta or 0)
        if d == 0:
            raise ValidationError("Enter a quantity")
        if g["stock"] + d < 0:
            raise ValidationError("Stock cannot go below zero")
        self.db.run("UPDATE ingredients SET stock = stock + ? WHERE id = ?", (d, ingredient_id))
        self.db.insert("stock_moves", {"ingredient_id": ingredient_id, "delta": d, "reason": (reason or "count").strip()[:40], "at": self.now_s()})
        return {"stock": g["stock"] + d}

    def log_waste(self, ingredient_id: int, qty: float, reason: str, staff_id: int | None) -> dict[str, Any]:
        g = self.db.row("SELECT * FROM ingredients WHERE id = ?", (ingredient_id,))
        if g is None:
            raise ValidationError("Ingredient not found")
        q = float(qty or 0)
        if q <= 0:
            raise ValidationError("Enter the wasted quantity")
        if q > g["stock"]:
            raise ValidationError("You cannot waste more than is in stock")
        if not (reason or "").strip():
            raise ValidationError("Write why it was wasted")
        self.db.run("UPDATE ingredients SET stock = stock - ? WHERE id = ?", (q, ingredient_id))
        self.db.insert("stock_moves", {"ingredient_id": ingredient_id, "delta": -q, "reason": "waste", "at": self.now_s()})
        self.db.insert("waste_log", {"ingredient_id": ingredient_id, "qty": q, "reason": reason.strip(), "cost": money(q * g["unit_cost"]), "staff_id": staff_id, "at": self.now_s()})
        return {"ok": True}

    def waste(self) -> dict[str, Any]:
        rows = self.db.rows("SELECT w.*, g.name AS ingredient, g.unit, i.name AS item, s.name AS staff FROM waste_log w LEFT JOIN ingredients g ON g.id = w.ingredient_id "
                            "LEFT JOIN items i ON i.id = w.item_id LEFT JOIN staff s ON s.id = w.staff_id ORDER BY w.at DESC LIMIT 80")
        month = (self.now() - timedelta(days=30)).strftime("%Y-%m-%d")
        return {"rows": rows, "cost30": money(self.db.value("SELECT SUM(cost) FROM waste_log WHERE at >= ?", (month,), 0.0)),
                "voids": self.db.rows("SELECT v.*, s.name AS staff, a.name AS approver, o.code FROM voids v JOIN orders o ON o.id = v.order_id LEFT JOIN staff s ON s.id = v.staff_id "
                                      "LEFT JOIN staff a ON a.id = v.approved_by ORDER BY v.at DESC LIMIT 40")}

    # ------------------------------------------------------------ purchasing
    def suggestions(self) -> list[dict[str, Any]]:
        out: dict[int, dict[str, Any]] = {}
        for g in self.inventory():
            if g["stock"] >= g["par"] or not g["supplier_id"]:
                continue
            need = round(g["par"] * 2 - g["stock"], 1)
            s = out.setdefault(g["supplier_id"], {"supplier_id": g["supplier_id"], "supplier": g["supplier"], "lines": [], "total": 0.0})
            s["lines"].append({"ingredient_id": g["id"], "name": g["name"], "unit": g["unit"], "qty": need, "unit_cost": g["unit_cost"]})
            s["total"] = money(s["total"] + need * g["unit_cost"])
        return list(out.values())

    def create_po(self, supplier_id: int, lines: list[dict[str, Any]], note: str = "") -> dict[str, Any]:
        if self.db.row("SELECT id FROM suppliers WHERE id = ?", (supplier_id,)) is None:
            raise ValidationError("Supplier not found")
        good = [ln for ln in lines if float(ln.get("qty", 0) or 0) > 0]
        if not good:
            raise ValidationError("Add at least one line with a quantity")
        po = self.db.insert("purchase_orders", {"supplier_id": supplier_id, "created_at": self.now_s(), "note": note})
        for ln in good:
            g = self.db.row("SELECT * FROM ingredients WHERE id = ?", (int(ln["ingredient_id"]),))
            if g is None:
                raise ValidationError("Ingredient not found")
            self.db.insert("po_lines", {"po_id": po, "ingredient_id": g["id"], "qty": float(ln["qty"]), "unit_cost": float(ln.get("unit_cost") or g["unit_cost"])})
        return self.purchase_order(po)

    def create_po_from_suggestion(self, supplier_id: int) -> dict[str, Any]:
        s = next((x for x in self.suggestions() if x["supplier_id"] == supplier_id), None)
        if s is None:
            raise ValidationError("Nothing is low for this supplier")
        return self.create_po(supplier_id, s["lines"], "Auto order from low stock")

    def purchase_order(self, po: int) -> dict[str, Any]:
        p = self.db.row("SELECT p.*, s.name AS supplier, s.lead_days FROM purchase_orders p JOIN suppliers s ON s.id = p.supplier_id WHERE p.id = ?", (po,))
        if p is None:
            raise ValidationError("Purchase order not found")
        p["lines"] = self.db.rows("SELECT l.*, g.name, g.unit FROM po_lines l JOIN ingredients g ON g.id = l.ingredient_id WHERE l.po_id = ?", (po,))
        p["total"] = money(sum(ln["qty"] * ln["unit_cost"] for ln in p["lines"]))
        return p

    def purchase_orders(self) -> list[dict[str, Any]]:
        return [self.purchase_order(int(r["id"])) for r in self.db.rows("SELECT id FROM purchase_orders ORDER BY id DESC LIMIT 40")]

    def set_po(self, po: int, status: str) -> dict[str, Any]:
        p = self.purchase_order(po)
        flow = {"draft": ("sent", "cancelled"), "sent": ("received", "cancelled")}
        if status not in flow.get(p["status"], ()):
            raise ValidationError("This order cannot move to that step")
        if status == "received":
            for ln in p["lines"]:
                self.db.run("UPDATE ingredients SET stock = stock + ?, unit_cost = ? WHERE id = ?", (ln["qty"], ln["unit_cost"], ln["ingredient_id"]))
                self.db.insert("stock_moves", {"ingredient_id": ln["ingredient_id"], "delta": ln["qty"], "reason": "delivery", "ref": f"PO {po}", "at": self.now_s()})
            self.db.update("purchase_orders", po, {"status": "received", "received_at": self.now_s()})
        else:
            self.db.update("purchase_orders", po, {"status": status})
        return self.purchase_order(po)

    def suppliers(self) -> list[dict[str, Any]]:
        return self.db.rows("SELECT s.*, (SELECT COUNT(*) FROM ingredients g WHERE g.supplier_id = s.id) AS ingredients FROM suppliers s ORDER BY name")

    # ------------------------------------------------------------ menu admin
    def menu_admin(self) -> dict[str, Any]:
        m = self.menu(True)
        sold = {r["item_id"]: r["q"] for r in self.db.rows("SELECT item_id, SUM(qty) AS q FROM order_items WHERE status != 'void' AND status != 'draft' AND added_at >= ? GROUP BY item_id",
                                                           ((self.now() - timedelta(days=30)).strftime("%Y-%m-%d"),))}
        recipes = self.db.rows("SELECT r.item_id, r.ingredient_id, r.qty, g.name, g.unit, g.unit_cost FROM recipe_lines r JOIN ingredients g ON g.id = r.ingredient_id")
        rec: dict[int, list[dict[str, Any]]] = {}
        for r in recipes:
            rec.setdefault(int(r["item_id"]), []).append(r)
        for it in m["items"]:
            it["sold30"] = int(sold.get(it["id"], 0))
            it["recipe"] = rec.get(it["id"], [])
            it["food_cost"] = money(sum(r["qty"] * r["unit_cost"] for r in it["recipe"])) or it["cost"]
            it["margin"] = round((it["price"] - it["food_cost"]) / it["price"] * 100) if it["price"] else 0
        m["ingredients"] = self.db.rows("SELECT id, name, unit FROM ingredients ORDER BY name")
        return m

    def save_item(self, data: dict[str, Any]) -> dict[str, Any]:
        name = (data.get("name") or "").strip()
        if len(name) < 2:
            raise ValidationError("Give the item a name")
        price = float(data.get("price") or 0)
        if price <= 0:
            raise ValidationError("The price must be above zero")
        cat = self.db.row("SELECT id FROM categories WHERE id = ?", (data.get("category_id"),))
        if cat is None:
            raise ValidationError("Pick a category")
        vals = {"category_id": cat["id"], "name": name, "description": (data.get("description") or "").strip()[:160], "price": money(price), "cost": money(float(data.get("cost") or 0)),
                "prep_min": max(1, int(data.get("prep_min") or 8)), "course": min(3, max(1, int(data.get("course") or 1))), "tags": (data.get("tags") or "").strip(),
                "tone": data.get("tone") or "#FF9367"}
        dup = self.db.row("SELECT id FROM items WHERE category_id = ? AND name = ?", (cat["id"], name))
        iid = data.get("id")
        if iid:
            if dup and dup["id"] != int(iid):
                raise ValidationError("This category already has an item with that name")
            self.db.update("items", int(iid), vals)
        else:
            if dup:
                raise ValidationError("This category already has an item with that name")
            iid = self.db.insert("items", vals)
        return {"id": int(iid)}

    def set_item_active(self, iid: int, active: bool) -> dict[str, Any]:
        self.item_row(iid)
        self.db.update("items", iid, {"active": 1 if active else 0})
        return {"id": iid, "active": active}

    def set_recipe(self, iid: int, lines: list[dict[str, Any]]) -> dict[str, Any]:
        self.item_row(iid)
        self.db.run("DELETE FROM recipe_lines WHERE item_id = ?", (iid,))
        for ln in lines:
            q = float(ln.get("qty") or 0)
            if q <= 0:
                continue
            if self.db.row("SELECT id FROM ingredients WHERE id = ?", (int(ln["ingredient_id"]),)) is None:
                raise ValidationError("Ingredient not found")
            self.db.run("INSERT OR REPLACE INTO recipe_lines (item_id, ingredient_id, qty) VALUES (?, ?, ?)", (iid, int(ln["ingredient_id"]), q))
        return {"ok": True}

    def add_modifier(self, iid: int, group: str, name: str, price: float, required: bool = False, max_pick: int = 1) -> dict[str, Any]:
        self.item_row(iid)
        group, name = (group or "").strip(), (name or "").strip()
        if not group or not name:
            raise ValidationError("Group and option names are needed")
        g = self.db.row("SELECT id FROM modifier_groups WHERE item_id = ? AND name = ?", (iid, group))
        gid = int(g["id"]) if g else self.db.insert("modifier_groups", {"item_id": iid, "name": group, "required": 1 if required else 0, "max_pick": max(1, int(max_pick or 1))})
        self.db.insert("modifiers", {"group_id": gid, "name": name, "price": money(float(price or 0))})
        return {"ok": True}

    # ------------------------------------------------------------ promotions
    def promotions(self) -> list[dict[str, Any]]:
        return self.db.rows("SELECT * FROM promotions ORDER BY active DESC, code")

    def add_promo(self, code: str, name: str, percent: float, min_total: float = 0, drinks_only: bool = False) -> dict[str, Any]:
        code = (code or "").strip().upper()
        if len(code) < 3 or not code.isalnum():
            raise ValidationError("A code has at least 3 letters or digits")
        if self.db.row("SELECT id FROM promotions WHERE code = ?", (code,)):
            raise ValidationError("This code already exists")
        p = float(percent or 0)
        if not 0 < p <= 50:
            raise ValidationError("A promo is between 1 and 50 percent")
        pid = self.db.insert("promotions", {"code": code, "name": (name or code).strip(), "percent": p, "min_total": float(min_total or 0), "drinks_only": 1 if drinks_only else 0})
        return {"id": pid}

    def toggle_promo(self, pid: int) -> dict[str, Any]:
        p = self.db.row("SELECT * FROM promotions WHERE id = ?", (pid,))
        if p is None:
            raise ValidationError("Promo not found")
        self.db.update("promotions", pid, {"active": 0 if p["active"] else 1})
        return {"active": not p["active"]}

    # ------------------------------------------------------------ staff
    def staff_admin(self) -> dict[str, Any]:
        week = (self.now() - timedelta(days=7)).strftime("%Y-%m-%d")
        rows = self.db.rows("SELECT * FROM staff ORDER BY active DESC, role, name")
        for r in rows:
            sh = self.db.rows("SELECT clock_in, clock_out, break_min FROM shifts WHERE staff_id = ? AND clock_in >= ?", (r["id"], week))
            hrs = 0.0
            for s in sh:
                end = parse(s["clock_out"]) if s["clock_out"] else self.now()
                hrs += max(0.0, (end - parse(s["clock_in"])).total_seconds() / 3600 - s["break_min"] / 60)
            r["hours7"] = round(hrs, 1)
            r["cost7"] = money(hrs * r["hourly_wage"])
            r["tips7"] = money(self.db.value("SELECT SUM(tip) FROM payments WHERE staff_id = ? AND at >= ?", (r["id"], week), 0.0))
            r["on_shift"] = bool(self.db.row("SELECT id FROM shifts WHERE staff_id = ? AND clock_out IS NULL", (r["id"],)))
            r.pop("pin", None)
        return {"staff": rows, "labor7": money(sum(r["cost7"] for r in rows)), "hours7": round(sum(r["hours7"] for r in rows), 1)}

    def add_staff(self, name: str, role: str, pin: str, wage: float, station: str = "", color: str = "#FF4C00") -> dict[str, Any]:
        name = (name or "").strip()
        if len(name) < 2:
            raise ValidationError("Enter the staff name")
        if role not in ("manager", "server", "cook", "host"):
            raise ValidationError("Unknown role")
        if not (pin or "").isdigit() or len(pin) != 4:
            raise ValidationError("A PIN has exactly 4 digits")
        if self.db.row("SELECT id FROM staff WHERE pin = ? AND active = 1", (pin,)):
            raise ValidationError("This PIN is already used")
        sid = self.db.insert("staff", {"name": name, "role": role, "pin": pin, "hourly_wage": float(wage or 0), "station": station, "color": color})
        return {"id": sid}

    def set_staff_active(self, sid: int, active: bool) -> dict[str, Any]:
        s = self.staff_row(sid)
        if s["role"] == "manager" and not active and self.db.value("SELECT COUNT(*) FROM staff WHERE role = 'manager' AND active = 1") <= 1:
            raise ValidationError("Keep at least one active manager")
        if not active and self.db.row("SELECT id FROM shifts WHERE staff_id = ? AND clock_out IS NULL", (sid,)):
            raise ValidationError("Clock this person out first")
        self.db.update("staff", sid, {"active": 1 if active else 0})
        return {"ok": True}

    def shifts(self, day: str = "") -> list[dict[str, Any]]:
        day = day or self.today()
        rows = self.db.rows("SELECT sh.*, s.name, s.role, s.color, s.hourly_wage FROM shifts sh JOIN staff s ON s.id = sh.staff_id WHERE substr(sh.clock_in, 1, 10) = ? ORDER BY sh.clock_in", (day,))
        for r in rows:
            end = parse(r["clock_out"]) if r["clock_out"] else self.now()
            r["hours"] = round(max(0.0, (end - parse(r["clock_in"])).total_seconds() / 3600 - r["break_min"] / 60), 2)
            r["open"] = r["clock_out"] is None
        return rows

    # ------------------------------------------------------------ reports
    def report(self, start: str, end: str) -> dict[str, Any]:
        orders = self.db.rows("SELECT * FROM orders WHERE status = 'paid' AND substr(opened_at, 1, 10) BETWEEN ? AND ? ORDER BY opened_at", (start, end))
        days: dict[str, dict[str, Any]] = {}
        hours = [0.0] * 24
        kinds: dict[str, float] = {}
        servers: dict[str, dict[str, Any]] = {}
        covers = 0
        disc = 0.0
        sales = 0.0
        net_sum = 0.0
        for o in orders:
            t = self.totals(int(o["id"]))
            d = o["opened_at"][:10]
            row = days.setdefault(d, {"day": d, "sales": 0.0, "orders": 0, "covers": 0})
            row["sales"] = money(row["sales"] + t["total"]); row["orders"] += 1; row["covers"] += o["guests"]
            hours[parse(o["opened_at"]).hour] += t["total"]
            kinds[o["kind"]] = kinds.get(o["kind"], 0.0) + t["total"]
            sv = servers.setdefault(str(o["server_id"] or 0), {"name": "", "sales": 0.0, "checks": 0, "tips": 0.0})
            sv["sales"] = money(sv["sales"] + t["total"]); sv["checks"] += 1; sv["tips"] = money(sv["tips"] + t["tips"])
            covers += o["guests"]; disc += t["discount"] + t["promo"] + t["happy"] + t["loyalty"]; sales += t["total"]; net_sum += t["net"]
        for k, v in servers.items():
            r = self.db.row("SELECT name FROM staff WHERE id = ?", (int(k),))
            v["name"] = r["name"] if r else "Online"
            v["avg"] = money(v["sales"] / v["checks"]) if v["checks"] else 0.0
        a, b = f"{start} 00:00:00", f"{end} 23:59:59"
        top = self.db.rows("SELECT oi.name, SUM(oi.qty) AS qty, SUM(oi.qty * (oi.price + COALESCE((SELECT SUM(price) FROM order_item_mods m WHERE m.order_item_id = oi.id), 0))) AS revenue "
                           "FROM order_items oi JOIN orders o ON o.id = oi.order_id WHERE o.status = 'paid' AND oi.status != 'void' AND o.opened_at BETWEEN ? AND ? GROUP BY oi.name ORDER BY qty DESC LIMIT 10", (a, b))
        cats = self.db.rows("SELECT c.name, c.color, SUM(oi.qty * oi.price) AS revenue, SUM(oi.qty) AS qty FROM order_items oi JOIN orders o ON o.id = oi.order_id JOIN items i ON i.id = oi.item_id "
                            "JOIN categories c ON c.id = i.category_id WHERE o.status = 'paid' AND oi.status != 'void' AND o.opened_at BETWEEN ? AND ? GROUP BY c.id ORDER BY revenue DESC", (a, b))
        methods = self.db.rows("SELECT p.method, SUM(p.amount) AS amount, COUNT(*) AS n FROM payments p JOIN orders o ON o.id = p.order_id WHERE o.opened_at BETWEEN ? AND ? GROUP BY p.method", (a, b))
        tips = money(self.db.value("SELECT SUM(p.tip) FROM payments p JOIN orders o ON o.id = p.order_id WHERE o.opened_at BETWEEN ? AND ?", (a, b), 0.0))
        cost = money(self.db.value("SELECT SUM(oi.qty * i.cost) FROM order_items oi JOIN orders o ON o.id = oi.order_id JOIN items i ON i.id = oi.item_id WHERE o.status = 'paid' AND oi.status != 'void' AND o.opened_at BETWEEN ? AND ?", (a, b), 0.0))
        voids = self.db.row("SELECT COUNT(*) AS n, COALESCE(SUM(amount), 0) AS amount FROM voids WHERE at BETWEEN ? AND ?", (a, b)) or {"n": 0, "amount": 0}
        labor = 0.0
        for s in self.db.rows("SELECT sh.clock_in, sh.clock_out, sh.break_min, st.hourly_wage FROM shifts sh JOIN staff st ON st.id = sh.staff_id WHERE sh.clock_in BETWEEN ? AND ?", (a, b)):
            stop = parse(s["clock_out"]) if s["clock_out"] else self.now()
            labor += max(0.0, (stop - parse(s["clock_in"])).total_seconds() / 3600 - s["break_min"] / 60) * s["hourly_wage"]
        rating = self.db.row("SELECT AVG(rating) AS r, COUNT(*) AS n FROM feedback WHERE at BETWEEN ? AND ?", (a, b)) or {"r": None, "n": 0}
        series = []
        d0 = datetime.strptime(start, "%Y-%m-%d")
        for i in range((datetime.strptime(end, "%Y-%m-%d") - d0).days + 1):
            k = (d0 + timedelta(days=i)).strftime("%Y-%m-%d")
            series.append(days.get(k, {"day": k, "sales": 0.0, "orders": 0, "covers": 0}))
        return {"sales": money(sales), "orders": len(orders), "avg_check": money(sales / len(orders)) if orders else 0.0, "covers": covers, "tips": tips, "discounts": money(disc),
                "food_cost_pct": round(cost / net_sum * 100, 1) if net_sum else 0.0, "labor_pct": round(labor / sales * 100, 1) if sales else 0.0, "labor": money(labor),
                "void_count": voids["n"], "void_amount": money(voids["amount"]), "rating": round(rating["r"], 2) if rating["r"] else None, "ratings": rating["n"],
                "series": series, "hours": [money(h) for h in hours], "kinds": [{"kind": k, "amount": money(v)} for k, v in sorted(kinds.items(), key=lambda x: -x[1])],
                "top": top, "categories": cats, "methods": methods, "servers": sorted(servers.values(), key=lambda s: -s["sales"])}

    def dashboard(self) -> dict[str, Any]:
        today = self.today()
        last = (self.now() - timedelta(days=7)).strftime("%Y-%m-%d")
        sales = lambda d: money(sum(self.totals(int(o["id"]))["total"] for o in self.db.rows("SELECT id FROM orders WHERE status = 'paid' AND substr(opened_at, 1, 10) = ?", (d,))))
        s_today, s_last = sales(today), sales(last)
        open_checks = self.db.rows("SELECT id FROM orders WHERE status = 'open'")
        open_total = money(sum(self.totals(int(o["id"]))["due"] for o in open_checks))
        fl = self.floor()
        k = self.kds()
        avg = self.db.value("SELECT AVG((julianday(ready_at) - julianday(fired_at)) * 1440) FROM order_items WHERE ready_at IS NOT NULL AND substr(fired_at, 1, 10) = ?", (today,), 0.0)
        inv = self.inventory()
        low = [g for g in inv if g["status"] != "ok"]
        spark = self.report((self.now() - timedelta(days=13)).strftime("%Y-%m-%d"), today)
        todays = self.report(today, today)
        res = self.reservations(today)
        upcoming = [r for r in res["rows"] if r["status"] == "booked"][:6]
        alerts: list[dict[str, str]] = []
        late = [t for t in k["tickets"] if t["tone"] == "late"]
        if late:
            alerts.append({"kind": "bad", "text": f"{len(late)} kitchen tickets are late", "go": "kitchen"})
        waiting = [r for r in self.expo()["runs"] if r["wait"] >= 4]
        if waiting:
            alerts.append({"kind": "warn", "text": f"{len(waiting)} plates are waiting at the pass", "go": "expo"})
        if low:
            alerts.append({"kind": "warn", "text": f"{len(low)} ingredients are below par", "go": "inventory"})
        gone = [r for r in res["rows"] if r["late"]]
        if gone:
            alerts.append({"kind": "info", "text": f"{len(gone)} guests are late for their booking", "go": "bookings"})
        return {"sales_today": s_today, "sales_last_week": s_last, "orders_today": todays["orders"], "covers_today": todays["covers"], "avg_check": todays["avg_check"],
                "open_checks": len(open_checks), "open_total": open_total, "tables": fl["counts"], "tables_total": len(fl["tables"]), "seats_used": fl["seats_used"], "seats_total": fl["seats_total"],
                "tickets": len(k["tickets"]), "late_tickets": len(late), "avg_ticket_min": round(avg, 1), "eighty_six": k["eighty_six"], "low_stock": low[:6], "low_count": len(low),
                "spark": [d["sales"] for d in spark["series"]], "hours": todays["hours"], "upcoming": upcoming, "res_covers": res["covers"], "alerts": alerts,
                "top": spark["top"][:5], "tips_today": todays["tips"], "clocked_in": self.db.value("SELECT COUNT(*) FROM shifts WHERE clock_out IS NULL")}

    def search(self, q: str) -> list[dict[str, Any]]:
        q = (q or "").strip()
        if len(q) < 2:
            return []
        out: list[dict[str, Any]] = []
        for r in self.db.rows("SELECT id, name, price FROM items WHERE name LIKE ? ORDER BY name LIMIT 5", (f"%{q}%",)):
            out.append({"kind": "item", "id": r["id"], "label": r["name"], "sub": f"{r['price']:.2f}"})
        for r in self.db.rows("SELECT id, name, phone FROM customers WHERE name LIKE ? OR phone LIKE ? ORDER BY name LIMIT 5", (f"%{q}%", f"%{q}%")):
            out.append({"kind": "guest", "id": r["id"], "label": r["name"], "sub": r["phone"]})
        for r in self.db.rows("SELECT o.id, o.code, o.status, t.label AS tl FROM orders o LEFT JOIN tables t ON t.id = o.table_id WHERE o.code LIKE ? ORDER BY o.id DESC LIMIT 5", (f"%{q}%",)):
            out.append({"kind": "order", "id": r["id"], "label": r["code"], "sub": f"{r['status']} {r['tl'] or ''}".strip()})
        for r in self.db.rows("SELECT id, name FROM ingredients WHERE name LIKE ? ORDER BY name LIMIT 4", (f"%{q}%",)):
            out.append({"kind": "stock", "id": r["id"], "label": r["name"], "sub": "Ingredient"})
        return out

    # ------------------------------------------------------------ demo clock (keeps the sample data current)
    def rebase(self) -> None:
        """Slide the whole history forward by whole days, and live checks by the minutes since the last run."""
        db = self.db
        today = self.now().date()
        row = db.row("SELECT value FROM meta WHERE key = 'anchor_date'")
        if row is None:
            db.run("INSERT OR REPLACE INTO meta (key, value) VALUES ('anchor_date', ?)", (today.isoformat(),))
        else:
            anchor = datetime.strptime(row["value"], "%Y-%m-%d").date()
            days = (today - anchor).days
            if days > 0:
                dt = [("orders", ["opened_at", "closed_at", "pickup_at"]), ("order_items", ["added_at", "fired_at", "ready_at", "served_at"]), ("payments", ["at"]),
                      ("shifts", ["clock_in", "clock_out"]), ("reservations", ["created_at"]), ("stock_moves", ["at"]), ("voids", ["at"]), ("waste_log", ["at"]),
                      ("feedback", ["at"]), ("purchase_orders", ["created_at", "received_at"])]
                for tbl, cols in dt:
                    for c in cols:
                        db.run(f"UPDATE {tbl} SET {c} = datetime({c}, '+{days} days') WHERE {c} IS NOT NULL")
                db.run(f"UPDATE reservations SET day = date(day, '+{days} days')")
                db.run("INSERT OR REPLACE INTO meta (key, value) VALUES ('anchor_date', ?)", (today.isoformat(),))
        seen = db.row("SELECT value FROM meta WHERE key = 'last_seen'")
        if seen is not None:
            mins = int((self.now() - parse(seen["value"])).total_seconds() // 60)
            if mins >= 15:
                m = f"+{mins} minutes"
                db.run(f"UPDATE orders SET opened_at = datetime(opened_at, '{m}') WHERE status = 'open'")
                db.run(f"UPDATE order_items SET added_at = datetime(added_at, '{m}'), fired_at = datetime(fired_at, '{m}'), ready_at = datetime(ready_at, '{m}'), "
                       f"served_at = datetime(served_at, '{m}') WHERE order_id IN (SELECT id FROM orders WHERE status = 'open')")
                db.run(f"UPDATE payments SET at = datetime(at, '{m}') WHERE order_id IN (SELECT id FROM orders WHERE status = 'open')")
                db.run(f"UPDATE shifts SET clock_in = datetime(clock_in, '{m}') WHERE clock_out IS NULL AND datetime(clock_in, '{m}') <= ?", (self.now_s(),))
        db.run("INSERT OR REPLACE INTO meta (key, value) VALUES ('last_seen', ?)", (self.now_s(),))

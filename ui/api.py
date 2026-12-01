"""UI tier: the JSON actions the web page calls. Each one is a thin wrapper over EmberHub."""

from __future__ import annotations

from typing import Any, Callable

from logic.hub import EmberHub


def _int(value: Any, default: int | None = None) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _ids(value: Any) -> list[int]:
    return [int(x) for x in (value or [])]


def build_routes(hub: EmberHub) -> dict[str, Callable[[dict, dict], Any]]:
    def add_item(q: dict, b: dict) -> Any:
        return hub.add_item(int(b["order_id"]), int(b["item_id"]), b.get("qty", 1), _ids(b.get("mods")), b.get("note", ""), b.get("seat", 0), _int(b.get("course")))

    def new_order(q: dict, b: dict) -> Any:
        oid = hub.new_order(b.get("kind", "dine_in"), _int(b.get("table_id")), _int(b.get("server_id")), b.get("guests", 1), _int(b.get("customer_id")),
                            b.get("guest_name", ""), None, b.get("pickup_at"), "pos", b.get("note", ""))
        return hub.detail(oid)

    return {
        # sign-in and shifts
        "/api/staff": lambda q, b: hub.staff_list(),
        "/api/signin": lambda q, b: hub.sign_in(int(b["staff_id"]), b.get("pin", "")),
        "/api/clockout": lambda q, b: hub.clock_out(int(b["staff_id"])),
        "/api/break": lambda q, b: hub.start_break(int(b["staff_id"]), b.get("minutes", 15)),
        "/api/handover": lambda q, b: hub.hand_over(int(b["order_id"]), int(b["to"])),
        # guest ordering
        "/api/guest/menu": lambda q, b: hub.menu(),
        "/api/guest/order": lambda q, b: hub.guest_order(b.get("name", ""), b.get("phone", ""), b.get("kind", "pickup"), b.get("items", []), b.get("minutes", 0),
                                                         b.get("promo", ""), b.get("table", ""), b.get("method", "card"), b.get("note", "")),
        "/api/guest/status": lambda q, b: hub.order_status(q.get("code", "")),
        "/api/guest/feedback": lambda q, b: hub.add_feedback(b.get("code", ""), b.get("rating", 0), b.get("comment", "")),
        "/api/guest/slots": lambda q, b: hub.slots(q.get("day", ""), int(q.get("party", 2))),
        "/api/guest/reserve": lambda q, b: hub.create_reservation(b.get("name", ""), b.get("phone", ""), b.get("party", 2), b.get("day", ""), b.get("at", ""), b.get("occasion", ""),
                                                                  b.get("note", ""), "web"),
        "/api/guest/tables": lambda q, b: [t["label"] for t in hub.floor()["tables"]],
        # floor and checks
        "/api/floor": lambda q, b: hub.floor(),
        "/api/seat": lambda q, b: hub.seat_walk_in(int(b["table_id"]), b.get("guests", 2), _int(b.get("server_id")), _int(b.get("customer_id"))),
        "/api/clean": lambda q, b: hub.set_cleaning(int(b["table_id"]), bool(b.get("dirty"))),
        "/api/move": lambda q, b: hub.move_check(int(b["order_id"]), int(b["table_id"])),
        "/api/table/add": lambda q, b: hub.add_table(int(b["area_id"]), b.get("label", ""), b.get("seats", 2), b.get("shape", "square"), b.get("x", 0), b.get("y", 0)),
        "/api/menu": lambda q, b: hub.menu(),
        "/api/order": lambda q, b: hub.detail(int(q["id"])),
        "/api/order/new": new_order,
        "/api/order/item": add_item,
        "/api/order/line": lambda q, b: hub.change_line(int(b["id"]), b.get("qty"), b.get("note"), b.get("course"), b.get("seat")),
        "/api/order/remove": lambda q, b: hub.remove_line(int(b["id"]), b.get("reason", ""), b.get("pin"), _int(b.get("staff_id"))),
        "/api/order/guests": lambda q, b: hub.set_guests(int(b["order_id"]), b.get("guests", 1)),
        "/api/order/note": lambda q, b: hub.set_note(int(b["order_id"]), b.get("note", "")),
        "/api/order/send": lambda q, b: hub.send(int(b["order_id"])),
        "/api/order/fire": lambda q, b: hub.fire_course(int(b["order_id"]), int(b["course"])),
        "/api/order/promo": lambda q, b: hub.apply_promo(int(b["order_id"]), b.get("code", "")),
        "/api/order/discount": lambda q, b: hub.apply_discount(int(b["order_id"]), b.get("percent", 0), b.get("reason", ""), b.get("pin")),
        "/api/order/guest": lambda q, b: hub.attach_customer(int(b["order_id"]), _int(b.get("customer_id"))),
        "/api/order/points": lambda q, b: hub.redeem_points(int(b["order_id"]), b.get("points", 0)),
        "/api/order/split": lambda q, b: hub.split_plan(int(b["order_id"]), b.get("ways", 2)),
        "/api/order/pay": lambda q, b: hub.pay(int(b["order_id"]), b.get("method", "card"), b.get("amount"), b.get("tip", 0), _int(b.get("staff_id")), b.get("seat", 0)),
        "/api/order/void": lambda q, b: hub.void_order(int(b["order_id"]), b.get("reason", ""), b.get("pin"), _int(b.get("staff_id"))),
        "/api/orders": lambda q, b: hub.orders(q.get("status", ""), q.get("q", ""), q.get("day", "")),
        # kitchen
        "/api/kds": lambda q, b: hub.kds(q.get("station", "")),
        "/api/bump": lambda q, b: hub.bump(_ids(b.get("ids"))),
        "/api/recall": lambda q, b: hub.recall(int(b["id"])),
        "/api/expo": lambda q, b: hub.expo(),
        "/api/serve": lambda q, b: hub.serve(_ids(b.get("ids"))),
        "/api/86": lambda q, b: hub.toggle_86(int(b["id"]), b.get("on")),
        # bookings and guests
        "/api/reservations": lambda q, b: hub.reservations(q.get("day", ""), q.get("status", "")),
        "/api/reservation/new": lambda q, b: hub.create_reservation(b.get("name", ""), b.get("phone", ""), b.get("party", 2), b.get("day", ""), b.get("at", ""), b.get("occasion", ""),
                                                                    b.get("note", ""), "phone", _int(b.get("table_id"))),
        "/api/reservation/set": lambda q, b: hub.set_reservation(int(b["id"]), b.get("status", "")),
        "/api/reservation/seat": lambda q, b: hub.seat_reservation(int(b["id"]), _int(b.get("server_id")), _int(b.get("table_id"))),
        "/api/slots": lambda q, b: hub.slots(q.get("day", ""), int(q.get("party", 2))),
        "/api/guests": lambda q, b: hub.guests_list(q.get("q", "")),
        "/api/guest": lambda q, b: hub.guest(int(q["id"])),
        "/api/guest/add": lambda q, b: hub.add_guest(b.get("name", ""), b.get("phone", ""), b.get("email", ""), b.get("allergies", ""), b.get("notes", "")),
        "/api/guest/update": lambda q, b: hub.update_guest(int(b["id"]), b.get("vip"), b.get("allergies"), b.get("notes")),
        # back office
        "/api/dashboard": lambda q, b: hub.dashboard(),
        "/api/report": lambda q, b: hub.report(q["start"], q["end"]),
        "/api/inventory": lambda q, b: hub.inventory(),
        "/api/stock/adjust": lambda q, b: hub.adjust_stock(int(b["id"]), b.get("delta", 0), b.get("reason", "")),
        "/api/waste": lambda q, b: hub.waste(),
        "/api/waste/add": lambda q, b: hub.log_waste(int(b["id"]), b.get("qty", 0), b.get("reason", ""), _int(b.get("staff_id"))),
        "/api/purchasing": lambda q, b: {"suggestions": hub.suggestions(), "orders": hub.purchase_orders(), "suppliers": hub.suppliers()},
        "/api/po/auto": lambda q, b: hub.create_po_from_suggestion(int(b["supplier_id"])),
        "/api/po/new": lambda q, b: hub.create_po(int(b["supplier_id"]), b.get("lines", []), b.get("note", "")),
        "/api/po/set": lambda q, b: hub.set_po(int(b["id"]), b.get("status", "")),
        "/api/menu/admin": lambda q, b: hub.menu_admin(),
        "/api/menu/save": lambda q, b: hub.save_item(b),
        "/api/menu/active": lambda q, b: hub.set_item_active(int(b["id"]), bool(b.get("active"))),
        "/api/menu/recipe": lambda q, b: hub.set_recipe(int(b["id"]), b.get("lines", [])),
        "/api/menu/modifier": lambda q, b: hub.add_modifier(int(b["id"]), b.get("group", ""), b.get("name", ""), b.get("price", 0), bool(b.get("required")), b.get("max_pick", 1)),
        "/api/promos": lambda q, b: hub.promotions(),
        "/api/promo/add": lambda q, b: hub.add_promo(b.get("code", ""), b.get("name", ""), b.get("percent", 0), b.get("min_total", 0), bool(b.get("drinks_only"))),
        "/api/promo/toggle": lambda q, b: hub.toggle_promo(int(b["id"])),
        "/api/team": lambda q, b: hub.staff_admin(),
        "/api/team/add": lambda q, b: hub.add_staff(b.get("name", ""), b.get("role", ""), b.get("pin", ""), b.get("wage", 0), b.get("station", "")),
        "/api/team/active": lambda q, b: hub.set_staff_active(int(b["id"]), bool(b.get("active"))),
        "/api/shifts": lambda q, b: hub.shifts(q.get("day", "")),
        "/api/search": lambda q, b: hub.search(q.get("q", "")),
    }

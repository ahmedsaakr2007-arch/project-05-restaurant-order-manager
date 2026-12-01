"""Sample data for Ember: 17 staff, 4 areas with 30 tables, 38 menu items with recipes and modifiers, 36 ingredients,
24 guests, about 20 days of paid checks (made through the real rules with a moving clock), live checks on the floor,
kitchen tickets, reservations, purchase orders, voids, waste and feedback.

    python data/seed.py
"""

from __future__ import annotations

import os
import random
import sys
from datetime import datetime, timedelta
from typing import Any

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from data.database import Database          # noqa: E402
from logic.exceptions import ValidationError  # noqa: E402
from logic.hub import EmberHub              # noqa: E402

STAFF = [  # name, role, pin, station, wage, colour
    ("Nadia Farouk", "manager", "1111", "", 28, "#D73C03"), ("Omar Haddad", "manager", "2222", "", 26, "#1D68B5"),
    ("Sara Mostafa", "server", "1234", "", 9, "#FF4C00"), ("Youssef Adel", "server", "2345", "", 9, "#2583E3"),
    ("Mariam Nabil", "server", "3456", "", 9, "#C42B44"), ("Karim Salem", "server", "4567", "", 9, "#00376D"),
    ("Layla Hamdy", "server", "4321", "", 9, "#BC3503"), ("Dina Fathy", "host", "5678", "", 8, "#932033"),
    ("Chef Tamer", "cook", "6789", "grill", 18, "#A12D02"), ("Hana Radwan", "cook", "7890", "fry", 14, "#164E88"),
    ("Mostafa Ezz", "cook", "8901", "cold", 12, "#2583E3"), ("Rania Sobhy", "cook", "9012", "pastry", 13, "#F24404"),
    ("Ziad Barakat", "cook", "0123", "bar", 11, "#1D68B5"), ("Abdo Lotfy", "cook", "3210", "grill", 14, "#7CB4EE"),
]
AREAS = [("Main hall", "#FF4C00"), ("Terrace", "#1D68B5"), ("Bar and lounge", "#C42B44"), ("Private room", "#BC3503")]
TABLES = [  # area index, label, seats, shape, x, y
    *[(0, f"T{i + 1}", s, sh, x, y) for i, (s, sh, x, y) in enumerate([(2, "square", 0, 0), (2, "square", 2, 0), (4, "square", 4, 0), (4, "square", 6, 0), (6, "booth", 8, 0),
                                                                         (4, "round", 0, 2), (4, "round", 2, 2), (4, "square", 4, 2), (2, "square", 6, 2), (6, "booth", 8, 2),
                                                                         (8, "square", 0, 4), (4, "square", 3, 4), (4, "square", 5, 4), (2, "square", 7, 4)])],
    *[(1, f"P{i + 1}", s, "round", x, y) for i, (s, x, y) in enumerate([(4, 0, 0), (4, 2, 0), (4, 4, 0), (6, 6, 0), (2, 0, 2), (2, 2, 2), (4, 4, 2), (6, 6, 2)])],
    *[(2, f"B{i + 1}", 2, "bar", i * 2, 0) for i in range(6)],
    (2, "L1", 4, "square", 0, 2), (2, "L2", 4, "square", 2, 2), (2, "L3", 6, "booth", 4, 2),
    (3, "V1", 10, "booth", 0, 0), (3, "V2", 12, "booth", 4, 0),
]
CATS = [("Starters", "#D73C03", "fry", 0), ("Salads", "#2583E3", "cold", 0), ("Grill", "#A12D02", "grill", 0), ("Burgers", "#FF4C00", "grill", 0), ("Pasta", "#BC3503", "fry", 0),
        ("Sides", "#626573", "fry", 0), ("Desserts", "#C42B44", "pastry", 0), ("Soft drinks", "#1D68B5", "bar", 1), ("Coffee and tea", "#393E4B", "bar", 1), ("Mocktails", "#164E88", "bar", 1)]
SUPPLIERS = [("Nile Fresh Produce", "Hossam Ali", "0100 555 0101", 1), ("Delta Meats and Poultry", "Ibrahim Zaki", "0100 555 0102", 2), ("Blue Coast Seafood", "Mona Said", "0100 555 0103", 1),
             ("Golden Mill Dry Goods", "Tarek Gad", "0100 555 0104", 3), ("Dairy Farm Co", "Heba Anwar", "0100 555 0105", 1), ("Beverage Hub", "Walid Samy", "0100 555 0106", 2)]
ING = [  # name, unit, base stock, par, cost, supplier index
    ("Beef mince", "kg", 40, 12, 9, 1), ("Chicken breast", "kg", 40, 12, 5.5, 1), ("Lamb", "kg", 25, 8, 12, 1), ("Ribeye", "kg", 20, 6, 18, 1), ("Sea bass", "kg", 14, 5, 14, 2),
    ("Shrimp", "kg", 12, 4, 16, 2), ("Chickpeas", "kg", 20, 6, 1.8, 3), ("Tahini", "kg", 8, 2, 6, 3), ("Potatoes", "kg", 60, 15, 0.7, 0), ("Tomatoes", "kg", 30, 10, 0.9, 0),
    ("Cucumber", "kg", 15, 5, 0.8, 0), ("Lettuce", "kg", 12, 4, 1.5, 0), ("Onions", "kg", 25, 8, 0.6, 0), ("Cheddar", "kg", 10, 3, 7, 4), ("Mozzarella", "kg", 14, 4, 6.5, 4),
    ("Pasta", "kg", 25, 8, 1.6, 3), ("Rice", "kg", 30, 10, 1.2, 3), ("Flour", "kg", 40, 12, 0.7, 3), ("Burger buns", "pcs", 120, 40, 0.25, 3), ("Pita bread", "pcs", 200, 60, 0.1, 3),
    ("Eggs", "pcs", 150, 50, 0.15, 4), ("Cream", "l", 12, 4, 3.5, 4), ("Milk", "l", 40, 12, 1.1, 4), ("Butter", "kg", 8, 2, 8, 4), ("Dark chocolate", "kg", 6, 2, 9, 3),
    ("Sugar", "kg", 20, 6, 0.9, 3), ("Coffee beans", "kg", 12, 4, 16, 5), ("Tea leaves", "kg", 3, 1, 12, 5), ("Lemons", "kg", 15, 5, 1.4, 0), ("Mint", "bunch", 40, 12, 0.3, 0),
    ("Soda water", "l", 80, 25, 0.5, 5), ("Orange juice", "l", 30, 10, 2.2, 5), ("Olive oil", "l", 25, 8, 5, 3), ("Strawberries", "kg", 8, 3, 4, 0), ("Dates", "kg", 6, 2, 4.5, 0), ("Ice", "kg", 100, 30, 0.1, 5),
]
DONE = [("Doneness", 1, 1, [("Rare", 0), ("Medium rare", 0), ("Medium", 0), ("Well done", 0)])]
BURGER = [("Add-ons", 0, 3, [("Extra cheese", 1.5), ("Bacon", 2.0), ("Fried egg", 1.0), ("Jalapenos", 0.8)]), ("Side", 1, 1, [("Fries", 0), ("Side salad", 0), ("Rice", 0)])]
SIZE = [("Size", 1, 1, [("Small", 0), ("Regular", 0.8), ("Large", 1.6)])]
MILK = [("Milk", 1, 1, [("Whole milk", 0), ("Oat milk", 0.8), ("Skimmed milk", 0)]), ("Extras", 0, 2, [("Extra shot", 1.0), ("Caramel", 0.7)])]
SUGAR = [("Sugar", 1, 1, [("Plain", 0), ("Medium", 0), ("Sweet", 0)])]
ITEMS = [  # cat, name, description, price, cost, prep, course, tags, calories, tone, recipe, modifier groups
    ("Starters", "Crispy Falafel", "Herby chickpea fritters, tahini dip", 6.5, 1.4, 7, 1, "veg", 380, "#FFB79A", [("Chickpeas", .12), ("Onions", .03), ("Olive oil", .05)], []),
    ("Starters", "Hummus and Warm Pita", "Silky chickpea purée, olive oil, paprika", 5.9, 1.2, 4, 1, "veg", 320, "#FFDBCC", [("Chickpeas", .1), ("Tahini", .03), ("Pita bread", 2)], []),
    ("Starters", "Baba Ghanoush", "Smoked aubergine, tahini, pomegranate", 6.2, 1.3, 5, 1, "veg", 290, "#FF9367", [("Tahini", .03), ("Onions", .02), ("Pita bread", 2)], []),
    ("Starters", "Calamari Fritti", "Crisp rings, lemon, garlic mayo", 9.5, 3.2, 9, 1, "", 450, "#FF6F35", [("Shrimp", .15), ("Flour", .05), ("Lemons", .03)], []),
    ("Starters", "Cheese Sambousek", "Pastry pockets with melted cheese", 6.8, 1.5, 8, 1, "veg", 410, "#FFB79A", [("Flour", .08), ("Mozzarella", .06)], []),
    ("Starters", "Crispy Chicken Wings", "Smoky glaze, ranch dip", 8.9, 2.8, 10, 1, "spicy", 560, "#FF4C00", [("Chicken breast", .25)], []),
    ("Salads", "Fattoush", "Crunchy pita, sumac, pomegranate dressing", 7.4, 1.6, 5, 1, "veg", 240, "#7CB4EE", [("Lettuce", .1), ("Tomatoes", .1), ("Cucumber", .08), ("Pita bread", 1)], []),
    ("Salads", "Greek Salad", "Feta-style cheese, olives, oregano", 8.2, 2.1, 5, 1, "veg", 280, "#D3E6F9", [("Tomatoes", .12), ("Cucumber", .1), ("Mozzarella", .05)], []),
    ("Salads", "Chicken Caesar", "Grilled chicken, parmesan, croutons", 9.0, 2.7, 6, 1, "", 480, "#7CB4EE", [("Lettuce", .15), ("Chicken breast", .1), ("Cheddar", .03)], []),
    ("Grill", "Mixed Grill Platter", "Lamb, kofta, tawook, rice, grilled veg", 24.5, 8.4, 22, 2, "", 1100, "#BC3503", [("Lamb", .15), ("Chicken breast", .15), ("Beef mince", .1), ("Rice", .1)], []),
    ("Grill", "Shish Tawook", "Marinated chicken skewers, garlic sauce", 14.9, 3.9, 15, 2, "", 640, "#D73C03", [("Chicken breast", .25), ("Rice", .1)], []),
    ("Grill", "Kofta Skewers", "Spiced beef, onions, tahini, rice", 15.5, 4.6, 15, 2, "", 720, "#A12D02", [("Beef mince", .22), ("Onions", .05), ("Rice", .1)], []),
    ("Grill", "Lamb Chops", "Rosemary and garlic, roast potatoes", 26.0, 10.5, 20, 2, "", 880, "#932033", [("Lamb", .35), ("Potatoes", .2)], []),
    ("Grill", "Ribeye Steak", "300g, charred, peppercorn butter", 29.5, 11.2, 18, 2, "", 950, "#932033", [("Ribeye", .3), ("Potatoes", .2)], DONE),
    ("Grill", "Grilled Sea Bass", "Whole fillet, lemon, herbs, rice", 23.0, 7.4, 18, 2, "", 520, "#2583E3", [("Sea bass", .3), ("Lemons", .05), ("Rice", .1)], []),
    ("Grill", "Garlic Shrimp", "Pan seared, butter, chilli, lemon", 19.5, 6.9, 12, 2, "spicy", 460, "#FF6F35", [("Shrimp", .22), ("Butter", .03)], []),
    ("Burgers", "Ember Classic Burger", "Beef patty, cheddar, tomato, house sauce", 11.9, 3.7, 12, 2, "", 780, "#FF4C00", [("Beef mince", .18), ("Burger buns", 1), ("Cheddar", .03), ("Tomatoes", .03), ("Lettuce", .02)], BURGER),
    ("Burgers", "Smoky BBQ Burger", "Beef, bacon, onion ring, BBQ glaze", 13.5, 4.4, 13, 2, "", 880, "#D73C03", [("Beef mince", .18), ("Burger buns", 1), ("Cheddar", .03), ("Onions", .04)], BURGER),
    ("Burgers", "Crispy Chicken Burger", "Buttermilk chicken, slaw, hot honey", 11.5, 3.3, 12, 2, "spicy", 760, "#FF9367", [("Chicken breast", .18), ("Burger buns", 1), ("Lettuce", .03)], BURGER),
    ("Burgers", "Falafel Burger", "Chickpea patty, tahini, pickles", 10.5, 2.4, 10, 2, "veg", 640, "#FFB79A", [("Chickpeas", .12), ("Burger buns", 1), ("Tahini", .02)], BURGER),
    ("Pasta", "Penne Arrabbiata", "Spicy tomato, garlic, basil", 10.9, 2.3, 11, 2, "veg,spicy", 560, "#BC3503", [("Pasta", .12), ("Tomatoes", .15), ("Olive oil", .02)], []),
    ("Pasta", "Fettuccine Alfredo", "Cream, parmesan, black pepper", 12.9, 3.1, 12, 2, "veg", 820, "#FFDBCC", [("Pasta", .12), ("Cream", .1), ("Cheddar", .04)], []),
    ("Pasta", "Chicken Pesto Pasta", "Basil pesto, grilled chicken, pine nuts", 13.5, 3.9, 13, 2, "", 740, "#FF9367", [("Pasta", .12), ("Chicken breast", .12), ("Olive oil", .03)], []),
    ("Pasta", "Seafood Linguine", "Shrimp, calamari, white wine, chilli", 17.5, 5.8, 14, 2, "", 690, "#2583E3", [("Pasta", .12), ("Shrimp", .12), ("Olive oil", .03)], []),
    ("Sides", "Skin-on Fries", "Sea salt, garlic aioli", 3.9, .7, 6, 2, "veg", 420, "#FFB79A", [("Potatoes", .25), ("Olive oil", .03)], []),
    ("Sides", "Rice Pilaf", "Vermicelli, butter, herbs", 3.5, .6, 5, 2, "veg", 310, "#FFDBCC", [("Rice", .12)], []),
    ("Sides", "Garlic Bread", "Toasted, garlic butter", 3.8, .9, 6, 2, "veg", 340, "#FF9367", [("Flour", .08), ("Butter", .02)], []),
    ("Desserts", "Molten Chocolate Cake", "Warm centre, vanilla cream", 8.5, 2.3, 12, 3, "veg", 620, "#932033", [("Dark chocolate", .06), ("Butter", .03), ("Eggs", 1), ("Flour", .03)], []),
    ("Desserts", "Om Ali", "Egyptian bread pudding, nuts, cream", 6.9, 1.7, 10, 3, "veg", 540, "#FFB79A", [("Milk", .2), ("Cream", .05), ("Sugar", .04), ("Flour", .03)], []),
    ("Desserts", "Basbousa and Ice Cream", "Semolina cake, syrup, vanilla scoop", 6.5, 1.5, 6, 3, "veg", 480, "#FF9367", [("Flour", .06), ("Sugar", .04), ("Cream", .05)], []),
    ("Desserts", "Strawberry Cheesecake", "Baked, berry compote", 7.9, 2.2, 4, 3, "veg", 510, "#F98699", [("Strawberries", .08), ("Cream", .08), ("Flour", .04)], []),
    ("Soft drinks", "Cola", "Chilled can", 2.5, .6, 1, 1, "", 140, "#FF4C00", [("Soda water", .33)], []),
    ("Soft drinks", "Sparkling Water", "Bottle, 330ml", 2.8, .5, 1, 1, "", 0, "#D3E6F9", [("Soda water", .33)], []),
    ("Soft drinks", "Fresh Orange Juice", "Pressed to order", 4.5, 1.5, 3, 1, "veg", 160, "#FF9367", [("Orange juice", .3)], SIZE),
    ("Soft drinks", "Lemonade with Mint", "Fresh lemon, mint, ice", 3.9, .9, 4, 1, "veg", 110, "#7CB4EE", [("Lemons", .1), ("Mint", .1), ("Sugar", .02), ("Ice", .2)], SIZE),
    ("Coffee and tea", "Espresso", "Double shot", 2.6, .4, 2, 1, "", 5, "#393E4B", [("Coffee beans", .018)], []),
    ("Coffee and tea", "Cappuccino", "Silky foam, single origin", 3.9, .8, 3, 1, "", 120, "#626573", [("Coffee beans", .018), ("Milk", .15)], MILK),
    ("Coffee and tea", "Caffe Latte", "Steamed milk, double shot", 4.2, .9, 3, 1, "", 150, "#8C8E9A", [("Coffee beans", .018), ("Milk", .2)], MILK),
    ("Coffee and tea", "Turkish Coffee", "Cardamom, brewed in a pot", 3.2, .5, 4, 1, "", 30, "#252A35", [("Coffee beans", .015), ("Sugar", .01)], SUGAR),
    ("Coffee and tea", "Mint Tea", "Fresh mint, honey on the side", 2.4, .3, 3, 1, "veg", 40, "#7CB4EE", [("Tea leaves", .004), ("Mint", .05), ("Sugar", .02)], []),
    ("Mocktails", "Strawberry Mojito", "Muddled berries, mint, lime, soda", 6.5, 1.6, 5, 1, "", 150, "#F98699", [("Strawberries", .05), ("Mint", .1), ("Lemons", .08), ("Soda water", .2), ("Ice", .2)], []),
    ("Mocktails", "Blue Lagoon", "Citrus, blue curacao syrup, soda", 6.2, 1.4, 5, 1, "", 160, "#2583E3", [("Lemons", .08), ("Sugar", .03), ("Soda water", .2), ("Ice", .2)], []),
    ("Mocktails", "Hibiscus Cooler", "Karkade, orange, crushed ice", 5.5, 1.1, 4, 1, "veg", 90, "#C42B44", [("Orange juice", .1), ("Sugar", .02), ("Ice", .25)], []),
]
GUESTS = [("Ahmed Mansour", "01012345601", 520, 14, "", "Likes the window table", 1), ("Salma Gamal", "01012345602", 410, 11, "Peanuts", "", 1), ("Hassan Barakat", "01012345603", 180, 5, "", "", 0),
          ("Nour El-Din", "01012345604", 95, 3, "", "", 0), ("Farida Amin", "01012345605", 260, 8, "Gluten", "Birthday in March", 0), ("Mahmoud Reda", "01012345606", 40, 2, "", "", 0),
          ("Yasmin Tarek", "01012345607", 330, 9, "", "Prefers the terrace", 0), ("Khaled Ibrahim", "01012345608", 610, 17, "", "Always orders the steak medium rare", 1),
          ("Heba Shawky", "01012345609", 150, 4, "Shellfish", "", 0), ("Tamer Hosny", "01012345610", 75, 2, "", "", 0), ("Rana Sherif", "01012345611", 220, 6, "", "", 0),
          ("Omar Fawzy", "01012345612", 480, 12, "", "Business lunches", 1), ("Mona Zaki", "01012345613", 120, 3, "Lactose", "", 0), ("Adel Samir", "01012345614", 60, 2, "", "", 0),
          ("Laila Hegazy", "01012345615", 300, 8, "", "", 0), ("Sherif Naguib", "01012345616", 35, 1, "", "", 0), ("Dalia Fouad", "01012345617", 190, 5, "", "", 0),
          ("Amr Diab", "01012345618", 90, 3, "", "", 0), ("Reem Kamel", "01012345619", 250, 7, "Nuts", "", 0), ("Walid Soliman", "01012345620", 140, 4, "", "", 0),
          ("Nada Ashraf", "01012345621", 20, 1, "", "", 0), ("Basem Youssef", "01012345622", 360, 10, "", "", 0), ("Ola Mahfouz", "01012345623", 110, 3, "", "", 0), ("Fady George", "01012345624", 50, 2, "", "", 0)]
PROMOS = [("WELCOME10", "Welcome offer", 10, 0, 0), ("FAMILY15", "Family table", 15, 40, 0), ("DRINKS20", "Drinks on us", 20, 0, 1), ("LUNCH10", "Business lunch", 10, 15, 0)]
COMMENTS = ["Great food and quick service", "The steak was perfect", "Loved the terrace", "A bit slow on a busy night", "Best falafel in town", "Friendly staff", "Burger was excellent", "Dessert was the highlight", "Lovely atmosphere", "Will come again"]


class Sim:
    def __init__(self, hub: EmberHub, rng: random.Random):
        self.hub, self.rng = hub, rng
        self.t = datetime.now()
        hub.clock = lambda: self.t
        self.menu = hub.menu(True)
        self.items = {i["id"]: i for i in self.menu["items"]}
        self.cats = {c["id"]: c for c in self.menu["categories"]}
        self.servers = [r["id"] for r in hub.db.rows("SELECT id FROM staff WHERE role = 'server'")]
        self.free_at: dict[int, datetime] = {}
        self.guests = [r["id"] for r in hub.db.rows("SELECT id FROM customers")]

    def pick(self, cat_names: list[str], n: int = 1, allow: set[int] | None = None) -> list[dict[str, Any]]:
        pool = [i for i in self.items.values() if self.cats[i["category_id"]]["name"] in cat_names and i["active"]]
        return [self.rng.choice(pool) for _ in range(n)]

    def add(self, oid: int, it: dict[str, Any], qty: int = 1, seat: int = 0) -> None:
        mods = []
        for g in it["groups"]:
            if g["required"] or self.rng.random() < 0.25:
                mods.append(self.rng.choice(g["options"])["id"])
        try:
            self.hub.add_item(oid, it["id"], qty, mods, "", seat)
        except ValidationError:
            pass

    def advance(self, minutes: float) -> None:
        self.t += timedelta(minutes=minutes)

    def cook_all(self, oid: int, *, serve: bool = True) -> None:
        hub = self.hub
        for li in hub.db.rows("SELECT id, item_id FROM order_items WHERE order_id = ? AND status = 'fired'", (oid,)):
            prep = self.items[li["item_id"]]["prep_min"]
            self.advance(0)
            ready = self.t + timedelta(minutes=prep * self.rng.uniform(0.7, 1.3))
            back = self.t
            self.t = ready
            hub.bump([li["id"]])
            self.t = back
        last = max([parse_t(r["ready_at"]) for r in hub.db.rows("SELECT ready_at FROM order_items WHERE order_id = ? AND ready_at IS NOT NULL", (oid,))] or [self.t])
        self.t = max(self.t, last)
        if serve:
            self.advance(self.rng.uniform(1, 3))
            if hub.db.row("SELECT id FROM order_items WHERE order_id = ? AND status = 'ready'", (oid,)):
                hub.serve_order(oid)

    def pay(self, oid: int, tip_rate: tuple[float, float]) -> None:
        hub = self.hub
        t = hub.totals(oid)
        method = self.rng.choices(["card", "cash", "wallet"], [60, 28, 12])[0]
        tip = round(t["total"] * self.rng.uniform(*tip_rate), 1) if self.rng.random() < 0.85 else 0
        order = hub.order_row(oid)
        if order["guests"] >= 4 and self.rng.random() < 0.3:
            plan = hub.split_plan(oid, 2)["parts"]
            hub.pay(oid, method, plan[0], round(tip / 2, 1), order["server_id"])
            hub.pay(oid, self.rng.choice(["card", "cash"]), plan[1], round(tip / 2, 1), order["server_id"])
        else:
            hub.pay(oid, method, None, tip, order["server_id"])

    def dine_in(self, guests: int, start: datetime, customer: int | None) -> None:
        hub = self.hub
        tables = [r for r in hub.db.rows("SELECT id, seats FROM tables WHERE active = 1 AND seats >= ? ORDER BY seats", (guests,)) if self.free_at.get(r["id"], datetime.min) <= start]
        if not tables:
            return
        tbl = tables[0] if self.rng.random() < 0.6 else self.rng.choice(tables[:4])
        self.t = start
        server = self.rng.choice(self.servers)
        oid = hub.new_order("dine_in", tbl["id"], server, guests, customer)
        self.advance(self.rng.uniform(2, 5))
        for _ in range(max(1, guests // 2)):
            self.add(oid, self.pick(["Starters", "Salads"])[0])
        for s in range(guests):
            self.add(oid, self.pick(["Grill", "Burgers", "Pasta"])[0], 1, s + 1)
            self.add(oid, self.pick(["Soft drinks", "Mocktails", "Coffee and tea"])[0], 1, s + 1)
        if self.rng.random() < 0.5:
            self.add(oid, self.pick(["Sides"])[0], 1 + guests // 3)
        if self.rng.random() < 0.45:
            self.add(oid, self.pick(["Desserts"])[0], 1 + guests // 3)
        if not hub.db.row("SELECT id FROM order_items WHERE order_id = ?", (oid,)):
            return
        hub.send(oid)
        self.cook_all(oid)
        for course in (2, 3):
            if hub.db.row("SELECT id FROM order_items WHERE order_id = ? AND course = ? AND status = 'held'", (oid, course)):
                self.advance(self.rng.uniform(8, 18))
                hub.fire_course(oid, course)
                self.cook_all(oid)
        if self.rng.random() < 0.2 and hub.db.row("SELECT id FROM promotions WHERE code = 'FAMILY15'") and hub.totals(oid)["subtotal"] >= 40:
            hub.apply_promo(oid, "FAMILY15")
        elif self.rng.random() < 0.1:
            hub.apply_discount(oid, 10, "Regular guest")
        if customer and self.rng.random() < 0.15:
            c = hub.db.row("SELECT points FROM customers WHERE id = ?", (customer,))
            if c and c["points"] >= 100:
                hub.redeem_points(oid, 100)
        self.advance(self.rng.uniform(12, 35))
        self.pay(oid, (0.08, 0.2))
        end = self.t + timedelta(minutes=self.rng.uniform(6, 14))
        hub.db.update("tables", tbl["id"], {"cleaning": 0})
        self.free_at[tbl["id"]] = end
        self.maybe_feedback(oid)

    def quick(self, kind: str, start: datetime, customer: int | None) -> None:
        hub = self.hub
        self.t = start
        oid = hub.new_order(kind, None, None if kind != "takeout" else self.rng.choice(self.servers), 1, customer, "Guest", None, None, "web" if kind == "online" else "pos")
        for _ in range(self.rng.randint(1, 3)):
            self.add(oid, self.pick(["Burgers", "Grill", "Pasta", "Salads"])[0], self.rng.randint(1, 2))
        if self.rng.random() < 0.6:
            self.add(oid, self.pick(["Soft drinks", "Coffee and tea", "Mocktails"])[0])
        if not hub.db.row("SELECT id FROM order_items WHERE order_id = ?", (oid,)):
            return
        hub.send(oid)
        self.cook_all(oid)
        self.advance(self.rng.uniform(2, 10))
        self.pay(oid, (0.0, 0.1))
        self.maybe_feedback(oid)

    def maybe_feedback(self, oid: int) -> None:
        if self.rng.random() < 0.28:
            code = self.hub.order_row(oid)["code"]
            self.hub.add_feedback(code, self.rng.choices([5, 4, 3, 2], [50, 32, 12, 6])[0], self.rng.choice(COMMENTS))


def parse_t(s: str) -> datetime:
    return datetime.strptime(s[:19], "%Y-%m-%d %H:%M:%S")


def seed(path: str | None = None, days: int = 20, quiet: bool = False) -> None:
    db = Database(path)
    db.init_schema()
    con = db.connect()
    con.execute("PRAGMA synchronous = OFF")
    con.execute("PRAGMA journal_mode = MEMORY")
    rng = random.Random(77)
    hub = EmberHub(db)
    real_now = datetime.now().replace(microsecond=0)
    for s in SUPPLIERS:
        db.insert("suppliers", {"name": s[0], "contact": s[1], "phone": s[2], "lead_days": s[3]})
    sup = [r["id"] for r in db.rows("SELECT id FROM suppliers ORDER BY id")]
    for n, role, pin, st, wage, col in STAFF:
        db.insert("staff", {"name": n, "role": role, "pin": pin, "station": st, "hourly_wage": wage, "color": col})
    ar = []
    for n, col in AREAS:
        ar.append(db.insert("areas", {"name": n, "color": col}))
    for a, label, seats, shape, x, y in TABLES:
        db.insert("tables", {"area_id": ar[a], "label": label, "seats": seats, "shape": shape, "x": x, "y": y, "w": 2 if shape in ("booth", "bar") else 1})
    cat_id: dict[str, int] = {}
    for i, (n, col, st, dr) in enumerate(CATS):
        cat_id[n] = db.insert("categories", {"name": n, "color": col, "station": st, "is_drink": dr, "sort": i})
    ing_id: dict[str, int] = {}
    for n, unit, stock, par, cost, si in ING:
        ing_id[n] = db.insert("ingredients", {"name": n, "unit": unit, "stock": stock, "par": par, "unit_cost": cost, "supplier_id": sup[si], "shelf_days": 3 if unit == "kg" else 7})
    for cat, name, desc, price, cost, prep, course, tags, cal, tone, recipe, groups in ITEMS:
        iid = db.insert("items", {"category_id": cat_id[cat], "name": name, "description": desc, "price": price, "cost": cost, "prep_min": prep, "course": course, "tags": tags, "calories": cal, "tone": tone})
        for ing, q in recipe:
            db.insert("recipe_lines", {"item_id": iid, "ingredient_id": ing_id[ing], "qty": q})
        for gname, req, mx, opts in groups:
            gid = db.insert("modifier_groups", {"item_id": iid, "name": gname, "required": req, "max_pick": mx})
            for on, op in opts:
                db.insert("modifiers", {"group_id": gid, "name": on, "price": op})
    for code, name, pct, mn, dr in PROMOS:
        db.insert("promotions", {"code": code, "name": name, "percent": pct, "min_total": mn, "drinks_only": dr})
    for n, ph, pts, vis, al, note, vip in GUESTS:
        db.insert("customers", {"name": n, "phone": ph, "email": n.lower().replace(" ", ".").replace("-", "") + "@example.com", "points": pts, "visits": vis, "allergies": al, "notes": note, "vip": vip})
    base = {n: stock for n, _, stock, *_ in ING}
    sim = Sim(hub, rng)
    staff_by_role: dict[str, list[dict[str, Any]]] = {}
    for r in db.rows("SELECT * FROM staff"):
        staff_by_role.setdefault(r["role"], []).append(r)

    # ---- history
    for back in range(days, -1, -1):
        day = (real_now - timedelta(days=back)).replace(hour=0, minute=0, second=0)
        wd = day.weekday()
        count = {4: 38, 5: 42, 3: 30, 6: 28}.get(wd, 22) + rng.randint(-4, 5)
        stamps = []
        for _ in range(count):
            if rng.random() < 0.38:
                stamps.append(day + timedelta(minutes=rng.randint(12 * 60 + 15, 15 * 60)))
            else:
                stamps.append(day + timedelta(minutes=rng.randint(18 * 60, 21 * 60 + 40)))
        stamps.sort()
        sim.free_at = {}
        limit = real_now - timedelta(minutes=100)
        for st in stamps:
            if back == 0 and st > limit:
                continue
            cust = rng.choice(sim.guests) if rng.random() < 0.38 else None
            roll = rng.random()
            if roll < 0.74:
                sim.dine_in(rng.choices([1, 2, 3, 4, 5, 6, 8], [4, 38, 14, 22, 8, 10, 4])[0], st, cust)
            elif roll < 0.88:
                sim.quick("online", st, cust)
            elif roll < 0.96:
                sim.quick("takeout", st, cust)
            else:
                sim.quick("delivery", st, cust)
        # restock overnight so the history never runs the kitchen dry
        for n, stock in base.items():
            cur = db.value("SELECT stock FROM ingredients WHERE id = ?", (ing_id[n],), 0.0)
            if back > 0 and cur < stock:
                sim.t = day + timedelta(hours=23, minutes=30)
                db.run("UPDATE ingredients SET stock = ? WHERE id = ?", (stock, ing_id[n]))
                db.insert("stock_moves", {"ingredient_id": ing_id[n], "delta": stock - cur, "reason": "delivery", "ref": "Weekly order", "at": sim.t.strftime("%Y-%m-%d %H:%M:%S")})
        # shifts for the day
        if back > 0 or True:
            crew = [staff_by_role["manager"][wd % 2]] + rng.sample(staff_by_role["server"], 3 + (wd in (4, 5))) + staff_by_role["host"] + rng.sample(staff_by_role["cook"], 4)
            for p in crew:
                cin = day + timedelta(hours=rng.choice([11, 11, 12, 16]), minutes=rng.choice([0, 15, 30]))
                cout = cin + timedelta(hours=rng.uniform(6.5, 9))
                if back == 0:
                    if cin > real_now - timedelta(minutes=30):
                        cin = real_now - timedelta(hours=2, minutes=rng.randint(0, 50))
                    cout = None
                db.insert("shifts", {"staff_id": p["id"], "clock_in": cin.strftime("%Y-%m-%d %H:%M:%S"), "clock_out": cout.strftime("%Y-%m-%d %H:%M:%S") if cout else None, "break_min": rng.choice([0, 15, 30])})
        sim.t = real_now
    hub.clock = lambda: real_now

    # ---- voids and waste history (through the manager rules)
    done = db.rows("SELECT oi.id, oi.order_id FROM order_items oi JOIN orders o ON o.id = oi.order_id WHERE o.status = 'paid' ORDER BY RANDOM() LIMIT 0")
    for _ in range(0):
        pass
    for g in rng.sample(list(ing_id.values()), 9):
        row = db.row("SELECT * FROM ingredients WHERE id = ?", (g,))
        if row:
            wd = rng.randint(1, 18)
            db.insert("waste_log", {"ingredient_id": g, "qty": round(rng.uniform(0.2, 1.5), 1), "reason": rng.choice(["Expired", "Dropped", "Over-prepped", "Spoiled"]), "cost": round(row["unit_cost"] * 0.8, 2),
                                    "staff_id": staff_by_role["cook"][0]["id"], "at": (real_now - timedelta(days=wd, hours=2)).strftime("%Y-%m-%d %H:%M:%S")})
    ords = db.rows("SELECT id, server_id, opened_at FROM orders WHERE status = 'paid' ORDER BY RANDOM() LIMIT 8")
    for o in ords:
        li = db.row("SELECT * FROM order_items WHERE order_id = ? AND status != 'void' LIMIT 1", (o["id"],))
        if li:
            amt = li["price"] * li["qty"]
            db.insert("voids", {"order_id": o["id"], "order_item_id": li["id"], "amount": amt, "reason": rng.choice(["Guest changed mind", "Wrong dish sent", "Cold on arrival"]), "staff_id": o["server_id"],
                                "approved_by": staff_by_role["manager"][0]["id"], "at": o["opened_at"]})

    # ---- purchase orders
    for i, s in enumerate(sup[:4]):
        po = db.insert("purchase_orders", {"supplier_id": s, "status": "received", "created_at": (real_now - timedelta(days=12 - i * 3)).strftime("%Y-%m-%d %H:%M:%S"),
                                           "received_at": (real_now - timedelta(days=10 - i * 3)).strftime("%Y-%m-%d %H:%M:%S"), "note": "Weekly order"})
        for g in db.rows("SELECT id, par, unit_cost FROM ingredients WHERE supplier_id = ? LIMIT 4", (s,)):
            db.insert("po_lines", {"po_id": po, "ingredient_id": g["id"], "qty": g["par"] * 2, "unit_cost": g["unit_cost"]})
    po = db.insert("purchase_orders", {"supplier_id": sup[5], "status": "sent", "created_at": (real_now - timedelta(hours=20)).strftime("%Y-%m-%d %H:%M:%S"), "note": "Drinks top-up"})
    for g in db.rows("SELECT id, par, unit_cost FROM ingredients WHERE supplier_id = ? LIMIT 3", (sup[5],)):
        db.insert("po_lines", {"po_id": po, "ingredient_id": g["id"], "qty": g["par"], "unit_cost": g["unit_cost"]})

    # ---- low stock so the alerts and purchasing page have work to do
    for name, left in (("Sea bass", 1.8), ("Dark chocolate", 1.1), ("Mint", 9), ("Lamb", 5.5), ("Strawberries", 2.2), ("Cream", 3.1), ("Tea leaves", 0.7)):
        db.run("UPDATE ingredients SET stock = ? WHERE id = ?", (left, ing_id[name]))
    db.run("UPDATE ingredients SET stock = 0 WHERE id = ?", (ing_id["Dates"],))
    hub.toggle_86(db.value("SELECT id FROM items WHERE name = 'Hibiscus Cooler'"), True)

    # ---- the floor right now: live checks at every stage
    today = real_now.strftime("%Y-%m-%d")
    mgr = staff_by_role["manager"][0]["id"]
    hub.clock = lambda: real_now
    srv = sim.servers
    live = [  # table, guests, minutes ago opened, stage, items
        ("T1", 2, 52, "eating", ["Fattoush", "Shish Tawook", "Kofta Skewers", "Lemonade with Mint", "Mint Tea"]),
        ("T3", 4, 34, "cooking", ["Crispy Falafel", "Hummus and Warm Pita", "Ribeye Steak", "Grilled Sea Bass", "Penne Arrabbiata", "Ember Classic Burger", "Cola", "Cola"]),
        ("T4", 3, 21, "cooking", ["Calamari Fritti", "Mixed Grill Platter", "Seafood Linguine", "Fresh Orange Juice"]),
        ("T5", 6, 61, "eating", ["Baba Ghanoush", "Lamb Chops", "Garlic Shrimp", "Fettuccine Alfredo", "Rice Pilaf", "Skin-on Fries", "Cappuccino", "Espresso"]),
        ("T6", 2, 9, "ordering", ["Greek Salad", "Smoky BBQ Burger"]),
        ("T8", 4, 27, "ready", ["Crispy Chicken Wings", "Crispy Chicken Burger", "Chicken Pesto Pasta", "Falafel Burger", "Strawberry Mojito", "Blue Lagoon"]),
        ("T11", 8, 44, "cooking", ["Cheese Sambousek", "Chicken Caesar", "Kofta Skewers", "Shish Tawook", "Mixed Grill Platter", "Lamb Chops", "Sparkling Water", "Cola"]),
        ("P1", 4, 16, "cooking", ["Crispy Falafel", "Smoky BBQ Burger", "Ember Classic Burger", "Penne Arrabbiata", "Lemonade with Mint"]),
        ("P4", 5, 38, "ready", ["Hummus and Warm Pita", "Grilled Sea Bass", "Garlic Shrimp", "Kofta Skewers", "Mint Tea"]),
        ("P7", 3, 12, "ordering", ["Fattoush", "Cappuccino"]),
        ("B2", 2, 6, "cooking", ["Ember Classic Burger", "Cola"]),
        ("L2", 3, 46, "dessert", ["Fettuccine Alfredo", "Chicken Pesto Pasta", "Om Ali", "Molten Chocolate Cake", "Caffe Latte"]),
        ("V1", 9, 70, "paying", ["Mixed Grill Platter", "Lamb Chops", "Ribeye Steak", "Garlic Shrimp", "Fattoush", "Baba Ghanoush", "Basbousa and Ice Cream", "Turkish Coffee"]),
    ]
    by_name = {i["name"]: i for i in sim.items.values()}
    for tl, guests, ago, stage, names in live:
        tb = db.row("SELECT id FROM tables WHERE label = ?", (tl,))
        if tb is None:
            continue
        start = real_now - timedelta(minutes=ago)
        sim.t = start
        hub.clock = lambda: sim.t
        cust = rng.choice(sim.guests) if rng.random() < 0.5 else None
        oid = hub.new_order("dine_in", tb["id"], srv[hash(tl) % len(srv)], guests, cust)
        sim.advance(3)
        for k, n in enumerate(names):
            sim.add(oid, by_name[n], 1, (k % guests) + 1)
        if stage == "ordering":
            sim.t = real_now
            continue
        hub.send(oid)
        sim.advance(1)
        if stage in ("eating", "dessert", "paying"):
            sim.t = start + timedelta(minutes=ago * 0.35)
            sim.cook_all(oid)
            for c in (2, 3):
                if stage == "eating" or (stage == "paying") or c == 2:
                    if hub.db.row("SELECT id FROM order_items WHERE order_id = ? AND course = ? AND status = 'held'", (oid, c)) and (c == 2 or stage in ("paying",)):
                        sim.advance(10)
                        hub.fire_course(oid, c)
                        sim.cook_all(oid)
            if stage == "dessert" and hub.db.row("SELECT id FROM order_items WHERE order_id = ? AND course = 3 AND status = 'held'", (oid,)):
                sim.t = real_now - timedelta(minutes=5)
                hub.fire_course(oid, 3)
            if stage == "paying":
                t = hub.totals(oid)
                sim.t = real_now - timedelta(minutes=3)
                hub.pay(oid, "card", round(t["due"] / 3, 2), 3.0, hub.order_row(oid)["server_id"])
        elif stage == "ready":
            sim.t = real_now - timedelta(minutes=5)
            for li in db.rows("SELECT id FROM order_items WHERE order_id = ? AND status = 'fired' AND station != 'pass' LIMIT 4", (oid,)):
                hub.bump([li["id"]])
        elif stage == "cooking" and ago > 30:
            sim.t = real_now - timedelta(minutes=14)
            for li in db.rows("SELECT id FROM order_items WHERE order_id = ? AND status = 'fired'", (oid,)):
                hub.bump([li["id"]])
        if stage == "cooking" and ago >= 16:
            sim.t = real_now - timedelta(minutes=rng.randint(3, 13))
            if hub.db.row("SELECT id FROM order_items WHERE order_id = ? AND course = 2 AND status = 'held'", (oid,)):
                hub.fire_course(oid, 2)
        sim.t = real_now
    for kind, ago, nm in (("takeout", 11, "Hassan"), ("online", 7, "Salma"), ("delivery", 4, "Mahmoud")):
        sim.t = real_now - timedelta(minutes=ago)
        oid = hub.new_order(kind, None, srv[0], 1, None, nm, None, (real_now + timedelta(minutes=20)).strftime("%Y-%m-%d %H:%M:%S"), "web" if kind != "takeout" else "pos")
        for n in rng.sample(["Ember Classic Burger", "Shish Tawook", "Penne Arrabbiata", "Fattoush", "Cola", "Cappuccino"], 3):
            sim.add(oid, by_name[n])
        hub.send(oid)
        if kind == "online":
            hub.pay(oid, "card", None, 0)
    sim.t = real_now
    hub.clock = lambda: real_now
    # dirty tables
    for tl in ("T2", "T9", "P2"):
        db.run("UPDATE tables SET cleaning = 1 WHERE label = ?", (tl,))

    # ---- reservations
    def book(day: str, at: str, name: str, party: int, status: str = "booked", table: str | None = None, occ: str = "", note: str = "", src: str = "phone") -> None:
        tid = db.row("SELECT id FROM tables WHERE label = ?", (table,)) if table else None
        ph = f"0101234{rng.randint(1000, 9999)}"
        cust = rng.choice(sim.guests) if rng.random() < 0.4 else None
        db.insert("reservations", {"customer_id": cust, "guest_name": name, "phone": ph, "party": party, "day": day, "at": at, "table_id": tid["id"] if tid else None, "status": status,
                                   "occasion": occ, "note": note, "source": src, "created_at": (real_now - timedelta(days=rng.randint(1, 6))).strftime("%Y-%m-%d %H:%M:%S")})
    for at, nm, p, st, tb, oc in (("12:30", "Business lunch Mansour", 4, "done", "T3", ""), ("13:00", "Ola Mahfouz", 2, "done", "T2", ""), ("14:00", "Fady George", 2, "no_show", "T9", ""),
                                  ("19:00", "Ahmed Mansour", 4, "booked", "T7", "Anniversary"), ("19:30", "Heba Shawky", 2, "booked", "P5", ""), ("20:00", "Salma Gamal", 6, "booked", "P4", "Birthday"),
                                  ("20:00", "Khaled Ibrahim", 2, "booked", "T9", ""), ("20:30", "Amr Diab and friends", 8, "booked", "T11", ""), ("21:00", "Reem Kamel", 4, "booked", "T12", ""),
                                  ("21:15", "Sherif Naguib", 3, "booked", "L1", "")):
        h, m = at.split(":")
        past = real_now.replace(hour=int(h), minute=int(m)) < real_now - timedelta(minutes=20)
        book(today, at, nm, p, st if (st != "booked" or not past) else "booked", tb, oc, "Window seat please" if nm.startswith("Ahmed") else "", "web" if p % 2 else "phone")
    for d in range(1, 8):
        day = (real_now + timedelta(days=d)).strftime("%Y-%m-%d")
        for k in range(rng.randint(4, 8)):
            hh = rng.choice(["12:30", "13:30", "19:00", "19:30", "20:00", "20:30", "21:00"])
            party = rng.choice([2, 2, 3, 4, 4, 5, 6, 8, 10])
            try:
                hub.create_reservation(rng.choice(GUESTS)[0], f"0102{rng.randint(1000000, 9999999)}", party, day, hh, rng.choice(["", "", "Birthday", "Business", "Anniversary"]), "", rng.choice(["web", "phone"]))
            except ValidationError:
                pass
    db.run("INSERT OR REPLACE INTO meta (key, value) VALUES ('anchor_date', ?)", (today,))
    db.run("INSERT OR REPLACE INTO meta (key, value) VALUES ('last_seen', ?)", (real_now.strftime("%Y-%m-%d %H:%M:%S"),))
    db.close()
    if not quiet:
        print("Sample data ready:", path or db.path)


if __name__ == "__main__":
    out = os.environ.get("APP_DB") or None
    if out and os.path.exists(out):
        os.remove(out)
    seed(out)

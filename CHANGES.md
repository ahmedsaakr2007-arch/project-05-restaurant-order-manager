# Ember - change list 02, section 20

Built from `ahmedsaakr2007-arch/project-05-restaurant-order-manager` at commit `a975b0b`.
Full files, not patches. No password, key, token or `.env` is in this zip; the
demo database (`ember.db`) and `__pycache__` are not either - the app creates and
seeds the database on first run.

## 20.1 README screenshots

`README.md` gains a **Screens** section with three 1280x800 light-mode window
shots in `screenshots/`: the order screen, the kitchen display and the Checks
list. This app has no narrow layout, so no 390-wide shot.

## 20.4 "Sent to kitchen" and "served" as order-level states

- `data/schema.sql`: `orders.status` CHECK is now
  `('open','sent','served','paid','void')`, so a check has a state of its own.
- `data/database.py`: new `upgrade()`. A CHECK constraint cannot be altered in
  place, so it rebuilds the `orders` table from the definition in `schema.sql`
  (one source of truth) and copies the rows, with foreign keys off for the
  rebuild. It does nothing when the database already carries the new states.
  `app.py` calls it on every start, so an existing `ember.db` keeps working.
- `logic/orders.py`: new `_sync_status(order_id)`. All items still new - Open;
  every item served - Served; anything in between - Sent. It runs after
  `add_item`, `send`, `fire_course`, `remove_line`, `bump` and `serve`, so the
  state follows the items without anyone setting it by hand. `sync_live_statuses()`
  does the same for every live check at start-up, which is how the seeded demo
  data gets its states.
- `logic/core.py`: `open_order()` accepts `open`, `sent` and `served`, so a check
  that has gone to the kitchen can still take items, fire a course and be paid.
- Open-check queries now read `status IN ('open','sent','served')` instead of
  `= 'open'`: the kitchen display, the pass, the floor map, the "table already
  has a check" checks, the clock-out busy count, the demo rebase and the
  "my checks" list. A sent or served check therefore still holds its table and
  stays on the kitchen board.
- `web/app.js`: the order screen shows the check's state under the table name,
  a **Serve N ready** button serves everything that is ready at the pass, and
  the Checks list has **Sent** and **Served** filters and opens those checks
  instead of showing them as a receipt. The order screen's guards now read "not
  paid and not void" rather than "open", so a sent check is still workable.

## Fixed defect found while building

The order screen blocked the menu tiles, the **Fire course** button and the line
dialog whenever the check was not `open`. That was harmless while the only states
were open, paid and void, but with the new `sent` and `served` states it would
have frozen every check the moment it went to the kitchen: no second round, no
firing the next course, no editing a line. Those guards now read "not paid and
not void", so a sent or served check stays fully workable until it is settled.

## Tests

`tests/test_hub.py` gains two tests:

- `test_check_goes_open_sent_served_paid` walks a check through open, sent,
  served, back to sent when a drink is added, served again, then paid, and
  checks the table stays taken while the check is live.
- `test_upgrade_lets_an_old_database_carry_sent_and_served` builds a database
  whose `orders` table has the old three-state CHECK, runs `upgrade()`, and
  checks the new states then work.

    python -m pytest tests -q   ->  32 passed, 1 skipped
    python app.py --check       ->  App built OK: 73 actions

## Out of scope, left alone

20.2 (add-item flow with modifiers), 20.3 (kitchen display by send time with
bump), 20.5 (split bill and per-item note) and 20.6 (table number on every
ticket) were checked in this repo and were already there; see ISSUES.md.

# Ember - issues, change list 02, section 20

## Fixed here

- **20.1 screenshots.** The README had no image. Added a Screens section with
  three shots, plus a short "Check states" section that explains the new states.
- **20.4 order-level states.** The order only had open/paid/void while the items
  had draft/held/fired/ready/served, so a check that had gone to the kitchen
  looked the same as one nobody had touched. Added `sent` and `served` to the
  order, kept in step with the items by `_sync_status()`, with an upgrade for an
  existing database, a state badge on the order screen, a **Serve N ready**
  button and Sent/Served filters on the Checks list.
- **Found while building, fixed:** the order screen disabled the menu, the fire
  course button and the line dialog whenever the check was not `open`. With the
  new states that would have frozen every check as soon as it was sent, so those
  guards now read "not paid and not void".
- **Found while building, fixed:** a check whose items had all been served still
  read `sent` in the seeded demo data, because nothing recalculated it. The
  start-up `sync_live_statuses()` fixes the demo data and any old database.

## Checked and confirmed already done

- **20.2 add-item flow with modifiers before the item lands.** Confirmed: the
  order screen has category tabs, item tiles and a dialog with modifier groups,
  note, seat and course, and the item only lands on the check when that dialog
  is confirmed.
- **20.3 kitchen view by send time with a done action.** Confirmed: the kitchen
  display lists open tickets oldest first with the age in minutes, per-item bump
  and **Bump all**, and the query orders by `fired_at, id`.
- **20.5 split bill and per-item note on the ticket.** Confirmed: the payment
  dialog splits 2/3/4/6 ways through `order/split`, the item note is captured in
  the item dialog and printed on the kitchen ticket.
- **20.6 table number on every ticket and on the check list.** Confirmed: the
  kitchen ticket head shows the table, the Checks list shows it under Type, and
  the kitchen query joins `tables`.

## Disputed

None.

## Out of scope

None.

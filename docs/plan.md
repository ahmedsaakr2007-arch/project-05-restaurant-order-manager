# Plan (Ember, restaurant order manager)

## Users
| User | What they do |
| --- | --- |
| Server | Signs in with a PIN, opens tables, takes orders with modifiers and courses, fires, splits and takes payment |
| Cook | Works the kitchen display by station, bumps and recalls tickets, marks items 86 |
| Host | Runs bookings and the floor plan, seats guests |
| Manager | Everything above plus the back office: menu and recipes, stock, purchasing, guests, team, offers, reports |
| Guest | Orders pickup or delivery online, books a table, tracks an order, leaves a rating |

## Look
Modelled on Toast POS: a charcoal terminal bar, Toast orange (#FF4C00 and #D73C03) for actions, Toast blue and red for status, a PIN pad sign-in and a kitchen display that is always dark with age coloured tickets. The back office has a left sidebar like Toast Web. References: Toast brand book (d2c9w5yn32a2ju.cloudfront.net/Toast-Brand-Book-Partners.pdf), Toast KDS overview (support.toasttab.com/en/article/Grid-KDS-Overview), Square table management (squareup.com).

## Rules (R1-R20)
Check needs items, one open check per table, 86 and stock block, required options, courses fire in order, kitchen flow, recipe stock take, manager PIN for big discounts, service charge for large parties, 14% tax, payment cap, void approval, booking hours, loyalty points, happy hour, late tickets, clock in on sign in, purchase suggestions, online order minimum, table cleaning after payment.

## Data (25 tables)
meta, staff, shifts, areas, tables, categories, items, modifier_groups, modifiers, customers, promotions, reservations, orders, order_items, order_item_mods, payments, ingredients, recipe_lines, suppliers, purchase_orders, po_lines, stock_moves, voids, waste_log, feedback.

## Demo data
First run builds 14 staff, 4 areas with 30 tables, 38 dishes with recipes and modifiers, 36 ingredients, 24 guests, about 590 paid checks over 20 days, 15 live checks, kitchen tickets of mixed ages, bookings, purchase orders, voids, waste and feedback.

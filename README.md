# Ember - Restaurant Order Manager

## Hosted demo
Live at https://ember-psi-six.vercel.app/ - no install.
The hosted demo seeds its database per instance, so it shows the screens with made-up
data and keeps your own choices in your browser.
Placing an order stops before payment.
Running it locally gives the desktop window and a real SQLite file in the project folder.
Every dish, table and price in the demo is invented.

Python app for restaurants: floor plan, quick orders, kitchen display, checks, table bookings, stock and sales reports.

## Run

    python app.py

Demo data is created on first run. All names and records in the demo data are made up.

---

## Desktop window

`python app.py` opens the app in a window of its own, never in a browser tab:

1. **pywebview** - a real desktop window (WebView2 on Windows). Install it once with
   `pip install pywebview`. The app still runs without it.
2. **Microsoft Edge or Google Chrome in app mode** - a window with no tabs and no
   address bar, used when pywebview is not installed.
3. **Your default browser** - the last resort, so the app always opens.

The server picks a free port every time, so all the projects can run at the same
time. Closing the window stops the server.

| Switch | What it does |
|---|---|
| `python app.py` | open the app window (the normal way) |
| `python app.py --browser` | use the default browser instead of a window |
| `python app.py --no-window` | serve only, open nothing (tests, servers) |
| `python app.py --check` | build everything and exit |

Building the .exe with auto-py-to-exe: **One File**, **Window Based**, Script
Location `app.py`, Additional Files `web` -> `web` and `data` -> `data`, an icon of your own
(this repository does not ship one), and in Advanced -> Hidden Imports add `webview`,
`webview.platforms.winforms`, `webview.platforms.edgechromium`, `clr` and
`clr_loader`. PyInstaller's bundled hooks then copy the WebView2 and .NET files
by themselves.

---

## Check states

A check (an order) has a state of its own, next to the state of each item on it:

| State | What it means |
|---|---|
| Open | nothing on the check has gone to the kitchen yet |
| Sent | at least one item is with the kitchen or on the table |
| Served | every item on the check has been served |
| Paid | the check is settled and the table goes to cleaning |
| Void | the check was cancelled |

The state follows the items by itself: sending moves the check to Sent, serving
the last item moves it to Served, and adding a drink to a served check puts it
back to Sent. A Sent or Served check still holds its table and can still take
items, be fired course by course and be paid. The Checks list filters on all
five, and the order screen shows the state next to the table name.

## Screens

| Screen | What it shows |
|---|---|
| `screenshots/order-screen.png` | the order screen, with the check's state and a "Serve N ready" action |
| `screenshots/kitchen.png` | the kitchen display, oldest ticket first, with per-ticket bump |
| `screenshots/checks.png` | the Checks list filtered to the Sent state |

## Diagrams

The four design diagrams for the project, drawn before the build, are in `docs/`:

![Use case diagram](docs/01-use-case-diagram.png)
![Activity diagram](docs/02-activity-diagram.png)
![Sequence diagram](docs/03-sequence-diagram.png)
![Data flow diagram](docs/04-data-flow-diagram.png)

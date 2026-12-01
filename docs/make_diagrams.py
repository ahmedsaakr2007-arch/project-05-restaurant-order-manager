"""Regenerate the four Ember diagrams (needs Graphviz `dot` and matplotlib).

    python docs/make_diagrams.py
"""

from __future__ import annotations

import os
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
FONT = "DejaVu Sans"
HEAD = f'bgcolor="white"; node [fontname="{FONT}", fontsize=11]; edge [fontname="{FONT}", fontsize=9, color="#54657a"];'

USE_CASE = f"""digraph usecase {{ rankdir=LR; {HEAD}
  guest [label="Guest", shape=box, style="rounded,filled", fillcolor="#FFDBCC"];
  staff [label="Server / Host", shape=box, style="rounded,filled", fillcolor="#D3E6F9"];
  cook [label="Cook", shape=box, style="rounded,filled", fillcolor="#DDF3E8"];
  mgr [label="Manager", shape=box, style="rounded,filled", fillcolor="#E4E6EE"];
  node [shape=ellipse, style=filled, fillcolor="white", color="#FF4C00"];
  g1 [label="Order pickup or delivery"]; g2 [label="Book a table"]; g3 [label="Track and rate an order"];
  s1 [label="Floor plan and seating"]; s2 [label="Take order, courses, modifiers"]; s3 [label="Split and pay, tip"]; s4 [label="Bookings"];
  c1 [label="Kitchen display, bump, recall"]; c2 [label="86 list"];
  m1 [label="Menu, recipes, margins"]; m2 [label="Stock and purchasing"]; m3 [label="Guests and offers"]; m4 [label="Team and shifts"]; m5 [label="Reports"];
  guest -> g1; guest -> g2; guest -> g3;
  staff -> s1; staff -> s2; staff -> s3; staff -> s4;
  cook -> c1; cook -> c2;
  mgr -> m1; mgr -> m2; mgr -> m3; mgr -> m4; mgr -> m5; mgr -> s2;
}}"""

DATA_FLOW = f"""digraph dfd {{ rankdir=LR; {HEAD}
  staff [label="Staff and guests", shape=box];
  web [label="Browser app\\n(HTML, CSS, JS)", shape=ellipse, style=filled, fillcolor="#FFDBCC"];
  api [label="JSON API\\n(73 routes)", shape=ellipse, style=filled, fillcolor="#D3E6F9"];
  hub [label="EmberHub\\nrules R1-R20", shape=ellipse, style=filled, fillcolor="#FFF1CC"];
  db [label="SQLite\\n25 tables", shape=cylinder, style=filled, fillcolor="#E4E6EE"];
  staff -> web [label="taps, PIN"]; web -> api [label="fetch"]; api -> hub [label="call"]; hub -> db [label="SQL"]; db -> hub; hub -> api; api -> web [label="JSON"];
}}"""

ACTIVITY = f"""digraph act {{ rankdir=TB; {HEAD} node [shape=box, style="rounded,filled", fillcolor="white", color="#FF4C00"];
  subgraph cluster_r {{ label="Server"; style=filled; fillcolor="#FFF1EA"; a1 [label="Seat guests, open check"]; a2 [label="Add items and options"]; a3 [label="Send to kitchen"]; a4 [label="Fire course 2"]; a5 [label="Split and take payment"]; }}
  subgraph cluster_s {{ label="System"; style=filled; fillcolor="#EEF4FC"; b1 [label="Check R2, R3, R4"]; b2 [label="Take recipe from stock"]; b3 [label="Totals: promo, service, tax"]; b4 [label="Table to cleaning"]; }}
  subgraph cluster_d {{ label="Kitchen"; style=filled; fillcolor="#EAF7F0"; c1 [label="Cook and bump"]; c2 [label="Pass: serve"]; }}
  a1 -> a2 -> b1 -> a3 -> b2 -> c1 -> c2 -> a4 -> b3 -> a5 -> b4;
}}"""

def render_dot(name: str, src: str) -> None:
    path = os.path.join(HERE, name + ".dot")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(src)
    subprocess.run(["dot", "-Tpng", "-Gdpi=130", path, "-o", os.path.join(HERE, name + ".png")], check=True)


def sequence() -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    actors = ["Server", "Browser", "API", "EmberHub", "SQLite"]
    msgs = [(0, 1, "add item with options"), (1, 2, "POST /api/order/item"), (2, 3, "add_item()"), (3, 4, "86, stock, modifier checks"), (4, 3, "rows"), (3, 2, "check lines"),
            (2, 1, "JSON"), (0, 1, "press Send"), (1, 2, "POST /api/order/send"), (2, 3, "send()"), (3, 4, "UPDATE lines, take recipe stock"), (3, 2, "tickets"), (2, 1, "JSON"), (1, 0, "kitchen shows ticket")]
    fig, ax = plt.subplots(figsize=(11, 7))
    for i, a in enumerate(actors):
        ax.text(i, 0.3, a, ha="center", fontsize=11, bbox=dict(boxstyle="round", fc="#FFDBCC", ec="#FF4C00"))
        ax.plot([i, i], [0, -len(msgs) - 0.5], color="#9ca3af", lw=1, ls="--")
    for n, (a, b, t) in enumerate(msgs):
        y = -n - 0.5
        ax.annotate("", xy=(b, y), xytext=(a, y), arrowprops=dict(arrowstyle="->", color="#D73C03"))
        ax.text((a + b) / 2, y + 0.1, t, ha="center", fontsize=9)
    ax.set_xlim(-0.5, 4.5)
    ax.set_ylim(-len(msgs) - 1, 1)
    ax.axis("off")
    fig.savefig(os.path.join(HERE, "03-sequence-diagram.png"), dpi=130, bbox_inches="tight")


if __name__ == "__main__":
    render_dot("01-use-case-diagram", USE_CASE)
    render_dot("02-activity-diagram", ACTIVITY)
    render_dot("04-data-flow-diagram", DATA_FLOW)
    sequence()

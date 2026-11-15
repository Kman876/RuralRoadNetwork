"""
cli.py - text-menu version of the Path-Finder (works without Tkinter)

Python only asks questions and shows answers; Prolog stores the roads and
finds the route (see prolog_link.py). Run:  python cli.py
"""

import os
import subprocess
import sys

from prolog_link import FOLDER, PrologError, find_route, get_places

METRICS = [("Shortest distance", "distance"), ("Fastest route", "time")]
AVOIDS = [("Unpaved roads", "unpaved"),
          ("Roads with broken cisterns", "broken_cisterns"),
          ("Roads with deep potholes", "deep_potholes"),
          ("Roads with falling rocks", "falling_rocks")]


# ---------------------------------------------------------------------------
# Input helpers: each one repeats the question until the answer is valid
# ---------------------------------------------------------------------------
def ask(prompt):
    """input() that quits cleanly if the input ends (Ctrl-D / Ctrl-Z)."""
    try:
        return input(prompt).strip()
    except EOFError:
        print("\nGoodbye.")
        sys.exit(0)


def ask_menu(title, labels):
    """Numbered menu; returns the 0-based index of the choice."""
    print("\n" + title)
    for i, label in enumerate(labels, 1):
        print("  %d. %s" % (i, label))
    while True:
        raw = ask("Choose 1-%d: " % len(labels))
        if raw.isdigit() and 1 <= int(raw) <= len(labels):
            return int(raw) - 1
        print("  Please type a number from 1 to %d." % len(labels))


def ask_place(prompt, places):
    """Pick a place by its number or by typing its name (any capitals)."""
    by_name = {p.lower(): p for p in places}
    while True:
        raw = ask(prompt)
        if raw.isdigit() and 1 <= int(raw) <= len(places):
            return places[int(raw) - 1]
        if raw.lower() in by_name:
            return by_name[raw.lower()]
        print("  '%s' is not in the list. Type its number or its name." % raw)


def ask_avoids():
    """Zero or more 'avoid' choices, typed like 1,3 (blank = avoid nothing)."""
    print("\nAvoid (closed, damaged and rainy-season roads are always skipped):")
    for i, (label, _) in enumerate(AVOIDS, 1):
        print("  %d. %s" % (i, label))
    while True:
        raw = ask("Numbers separated by commas, or press Enter for none: ")
        if raw == "":
            return []
        parts = [p.strip() for p in raw.replace(" ", ",").split(",") if p.strip()]
        if all(p.isdigit() and 1 <= int(p) <= len(AVOIDS) for p in parts):
            keys = []
            for p in parts:                     # keep order, drop repeats
                key = AVOIDS[int(p) - 1][1]
                if key not in keys:
                    keys.append(key)
            return keys
        print("  Use numbers from 1 to %d, like 1,3." % len(AVOIDS))


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------
def number(text):
    """Prolog sends numbers as text; show whole numbers without '.0'."""
    try:
        value = float(text)
    except ValueError:
        return text
    return str(int(value)) if value == int(value) else "%.1f" % value


def show_result(result, start, end, metric_label, avoid_labels):
    print("\n" + "=" * 54)
    if result is None:
        print("NO PATH AVAILABLE from %s to %s" % (start, end))
        if avoid_labels:
            print("Avoiding: " + ", ".join(avoid_labels))
        print("Try fewer 'avoid' choices, or ask an admin to reopen roads.")
    else:
        path, km, mins = result
        print("ROUTE FOUND  (%s)" % metric_label)
        if avoid_labels:
            print("Avoiding       : " + ", ".join(avoid_labels))
        print("Places on path : " + " -> ".join(path))
        print("Stops          : %d" % len(path))
        print("Total distance : %s km" % number(km))
        print("Total time     : %s minutes" % number(mins))
    print("=" * 54)


# ---------------------------------------------------------------------------
# The two things a user can do
# ---------------------------------------------------------------------------
def route_flow():
    places = get_places()                       # asked fresh: admin may have edited
    print("\nPlaces in the network:")
    for i, p in enumerate(places, 1):
        print("  %2d. %s" % (i, p))

    start = ask_place("\nStart (number or name): ", places)
    end = ask_place("Destination (number or name): ", places)
    while end == start:
        print("  The destination must be different from the start.")
        end = ask_place("Destination (number or name): ", places)

    m = ask_menu("Best route means:", [label for label, _ in METRICS])
    avoid = ask_avoids()
    avoid_labels = [label for label, key in AVOIDS if key in avoid]

    result = find_route(start, end, METRICS[m][1], avoid)   # Prolog searches
    show_result(result, start, end, METRICS[m][0], avoid_labels)


def admin_flow():
    """The admin program is roads.py (P1); it writes the facts to roads.pl."""
    script = os.path.join(FOLDER, "roads.py")
    if not os.path.exists(script):
        print("\nCould not find roads.py in %s" % FOLDER)
        return
    subprocess.run([sys.executable, script], cwd=FOLDER)


def main():
    print("=== Path-Finder for Rural Roads ===")
    while True:
        try:
            c = ask_menu("MAIN MENU",
                         ["Find a route", "Administrator (update roads)", "Exit"])
            if c == 0:
                route_flow()
            elif c == 1:
                admin_flow()
            else:
                print("Goodbye.")
                return
        except PrologError as err:               # keep running after a Prolog problem
            print("\n[Prolog problem] %s" % err)
        except KeyboardInterrupt:
            print("\nGoodbye.")
            return


if __name__ == "__main__":
    main()

"""
prolog_link.py - the Python <-> Prolog link (shared by the GUI and the menus)

Python is only the interface. Each call starts SWI-Prolog, loads
pathfinder.pl (which loads rules.pl and roads.pl), runs ONE goal and reads
back what Prolog printed. Because roads.pl is reloaded every time, changes
made by the admin program (roads.py) show up on the very next search.

Goals used (all defined in pathfinder.pl):
    gui_places                              one place name per line
    gui_route(Start, End, Metric, Avoid)    PATH / KM / MINS lines, or NOPATH
"""

import os
import subprocess

# Where SWI-Prolog is installed. If "swipl" is not found on Windows, put the
# full path here, for example r"C:\Program Files\swipl\bin\swipl.exe"
PROLOG_EXE = "swipl"

# pathfinder.pl, rules.pl and roads.pl must be in the same folder as this file
FOLDER = os.path.dirname(os.path.abspath(__file__))
PROLOG_FILE = os.path.join(FOLDER, "pathfinder.pl")


class PrologError(Exception):
    """Prolog could not be started, was too slow, or gave no answer.
    Kept separate from 'no path' so a broken Prolog file is never shown to
    the user as if there were simply no route."""


def run_prolog(goal):
    """Runs one Prolog goal and returns the lines it printed."""
    if not os.path.exists(PROLOG_FILE):
        raise PrologError("Cannot find pathfinder.pl in:\n%s" % FOLDER)

    command = [PROLOG_EXE, "-q", "-s", PROLOG_FILE, "-g", goal, "-t", "halt"]
    try:
        result = subprocess.run(command, capture_output=True, text=True,
                                encoding="utf-8", errors="replace",
                                cwd=FOLDER, timeout=30)
    except FileNotFoundError:
        raise PrologError("Could not start SWI-Prolog. Install it, or set "
                          "PROLOG_EXE at the top of prolog_link.py.")
    except subprocess.TimeoutExpired:
        raise PrologError("Prolog took too long to answer.")

    lines = result.stdout.strip().splitlines()
    if not lines:
        # Prolog printed nothing: show what it complained about (stderr)
        detail = result.stderr.strip() or "Prolog gave no answer."
        raise PrologError(detail[:500])
    return lines


def prolog_atom(text):
    """Wraps text in single quotes so Prolog reads it as one name."""
    return "'" + text.replace("\\", "\\\\").replace("'", "\\'") + "'"


def get_places():
    """Asks Prolog for every place in the road network."""
    return run_prolog("gui_places")


def find_route(start, end, metric, avoid):
    """
    Asks Prolog for the best route.
    Returns (path_list, km, mins), or None when there is no route.
    Raises PrologError if Prolog itself fails.
    """
    avoid_list = "[" + ",".join(avoid) + "]"
    goal = "gui_route(%s,%s,%s,%s)" % (prolog_atom(start), prolog_atom(end),
                                        metric, avoid_list)
    lines = run_prolog(goal)

    if lines[0] == "NOPATH":
        return None

    path, km, mins = [], 0, 0
    for line in lines:
        if line.startswith("PATH\t"):
            path = line.split("\t")[1:]
        elif line.startswith("KM\t"):
            km = line.split("\t")[1]
        elif line.startswith("MINS\t"):
            mins = line.split("\t")[1]
    if not path:
        raise PrologError("Unexpected reply from Prolog:\n" + "\n".join(lines[:5]))
    return path, km, mins

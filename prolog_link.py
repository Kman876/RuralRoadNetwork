import os
import subprocess

from roads import NO_PROLOG, find_swipl

# Set only to override the locator in roads.py (tests do this).
PROLOG_EXE = None

# pathfinder.pl, rules.pl and roads.pl must be in the same folder as this file
FOLDER = os.path.dirname(os.path.abspath(__file__))
PROLOG_FILE = os.path.join(FOLDER, "pathfinder.pl")


class PrologError(Exception):
    """Prolog could not be started, was too slow, or gave no answer.
    Kept separate from 'no path' so a broken Prolog file is never shown to
    the user as if there were simply no route."""


METRICS = ("distance", "time")


def number(text):
    """Prolog sends numbers as text; show whole numbers without '.0'."""
    try:
        value = float(text)
    except ValueError:
        return text
    return str(int(value)) if value == int(value) else "%.1f" % value


def run_prolog(goal, allow_empty=False):
    """Runs one Prolog goal and returns the lines it printed."""
    if not os.path.exists(PROLOG_FILE):
        raise PrologError("Cannot find pathfinder.pl in:\n%s" % FOLDER)

    swipl = PROLOG_EXE or find_swipl()
    if swipl is None:
        raise PrologError(NO_PROLOG)

    command = [swipl, "-q", "-s", PROLOG_FILE, "-g", goal, "-t", "halt"]
    try:
        result = subprocess.run(command, capture_output=True, text=True,
                                encoding="utf-8", errors="replace",
                                cwd=FOLDER, timeout=30)
    except subprocess.TimeoutExpired:
        raise PrologError("Prolog took too long to answer.")
    except OSError as err:
        # includes FileNotFoundError / WinError 2 when the path is wrong
        raise PrologError("Could not start SWI-Prolog (%s).\n\n%s"
                          % (err, NO_PROLOG))

    # A load problem (bad roads.pl) must never reach the user as "no route":
    # Prolog would have skipped the broken facts and answered from the rest.
    if result.returncode != 0 or "ERROR" in result.stderr or "Warning:" in result.stderr:
        raise PrologError(result.stderr.strip()[:500] or
                          "Prolog stopped with an error.")

    lines = result.stdout.strip().splitlines()
    if not lines and not allow_empty:
        # Prolog printed nothing: show what it complained about (stderr)
        detail = result.stderr.strip() or "Prolog gave no answer."
        raise PrologError(detail[:500])
    return lines


def prolog_atom(text):
    """Wraps text in single quotes so Prolog reads it as one name."""
    return "'" + text.replace("\\", "\\\\").replace("'", "\\'") + "'"


def get_places():
    """Asks Prolog for every place in the road network ([] if there are none)."""
    return run_prolog("gui_places", allow_empty=True)


def find_route(start, end, metric, avoid):
    """
    Asks Prolog for the best route.
    Returns (path_list, km, mins), or None when there is no route.
    Raises PrologError if Prolog itself fails.
    """
    if metric not in METRICS:
        raise PrologError("Unknown metric %r: use one of %s"
                          % (metric, ", ".join(METRICS)))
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
    return path, number(km), number(mins)

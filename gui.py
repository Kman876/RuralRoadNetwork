"""
Path-Finder for Rural Roads - Python interface (GUI)

This program is only the interface. The road network and the path-finding
algorithm live in the Prolog file. Python asks Prolog for the list of places,
sends the user's choices, and shows the answer.
"""

import os
import subprocess
import tkinter as tk
from tkinter import ttk, messagebox

# Where SWI-Prolog is installed. If "swipl" is not found on Windows, put the
# full path here, for example r"C:\Program Files\swipl\bin\swipl.exe"
PROLOG_EXE = "swipl"

# pathfinder.pl, rules.pl and roads.pl must be in the same folder as this file
FOLDER = os.path.dirname(os.path.abspath(__file__))
PROLOG_FILE = os.path.join(FOLDER, "pathfinder.pl")


def run_prolog(goal):
    """Runs one Prolog goal and returns the lines it printed."""
    command = [PROLOG_EXE, "-q", "-s", PROLOG_FILE, "-g", goal, "-t", "halt"]
    result = subprocess.run(command, capture_output=True, text=True,
                            encoding="utf-8", errors="replace",
                            cwd=FOLDER, timeout=30)
    return result.stdout.strip().splitlines()


def prolog_atom(text):
    """Wraps text in single quotes so Prolog reads it as one name."""
    return "'" + text.replace("\\", "\\\\").replace("'", "\\'") + "'"


def get_places():
    """Asks Prolog for every place in the road network."""
    return run_prolog("gui_places")


def get_algorithm(metric):
    """Asks Prolog which algorithm it chose for this criteria."""
    lines = run_prolog("gui_algorithm(%s)" % metric)
    if lines:
        return lines[0]
    return "-"


def find_route(start, end, metric, avoid):
    """
    Asks Prolog for the best route.
    Returns (path_list, km, mins), or None when there is no route.
    """
    avoid_list = "[" + ",".join(avoid) + "]"
    goal = "gui_route(%s,%s,%s,%s)" % (prolog_atom(start), prolog_atom(end),
                                        metric, avoid_list)
    lines = run_prolog(goal)

    if not lines or lines[0] == "NOPATH":
        return None

    path, km, mins = [], 0, 0
    for line in lines:
        if line.startswith("PATH\t"):
            path = line.split("\t")[1:]
        elif line.startswith("KM\t"):
            km = line.split("\t")[1]
        elif line.startswith("MINS\t"):
            mins = line.split("\t")[1]
    return path, km, mins


class PathFinderApp:
    """The main window: choices on the left, results on the right."""

    def __init__(self, root):
        self.root = root
        root.title("Path-Finder for Rural Roads")
        root.geometry("760x430")

        try:
            self.places = get_places()
        except (FileNotFoundError, subprocess.TimeoutExpired):
            messagebox.showerror(
                "Prolog not found",
                "Could not start SWI-Prolog. Install it, or set PROLOG_EXE "
                "at the top of this file.")
            root.destroy()
            return

        self.build_choices()
        self.build_results()

    def build_choices(self):
        frame = ttk.LabelFrame(self.root, text="Your trip", padding=12)
        frame.grid(row=0, column=0, padx=12, pady=12, sticky="n")

        ttk.Label(frame, text="From").grid(row=0, column=0, sticky="w")
        self.start_box = ttk.Combobox(frame, values=self.places, state="readonly", width=26)
        self.start_box.grid(row=1, column=0, pady=(0, 8))

        ttk.Label(frame, text="To").grid(row=2, column=0, sticky="w")
        self.end_box = ttk.Combobox(frame, values=self.places, state="readonly", width=26)
        self.end_box.grid(row=3, column=0, pady=(0, 8))

        ttk.Label(frame, text="Best route means").grid(row=4, column=0, sticky="w")
        self.metric = tk.StringVar(value="distance")
        ttk.Radiobutton(frame, text="Shortest distance", variable=self.metric,
                        value="distance").grid(row=5, column=0, sticky="w")
        ttk.Radiobutton(frame, text="Fastest route", variable=self.metric,
                        value="time").grid(row=6, column=0, sticky="w")

        ttk.Label(frame, text="Avoid").grid(row=7, column=0, sticky="w", pady=(8, 0))
        self.avoid_vars = {}
        # Avoid closed roads starts ticked. If the user unticks it, the route
        # is allowed to use roads the admin has closed.
        choices = [("unpaved", "Avoid unpaved roads", False),
                   ("closed", "Avoid closed roads", True),
                   ("broken_cisterns", "Avoid roads with broken cisterns", False),
                   ("deep_potholes", "Avoid roads with deep potholes", False)]
        for row, (key, label, start_on) in enumerate(choices, start=8):
            var = tk.BooleanVar(value=start_on)
            self.avoid_vars[key] = var
            ttk.Checkbutton(frame, text=label, variable=var).grid(row=row, column=0, sticky="w")

        ttk.Button(frame, text="Find route", command=self.on_find).grid(
            row=12, column=0, pady=(12, 0), sticky="ew")

    def build_results(self):
        frame = ttk.LabelFrame(self.root, text="Result", padding=12)
        frame.grid(row=0, column=1, padx=(0, 12), pady=12, sticky="nsew")
        self.root.columnconfigure(1, weight=1)
        self.root.rowconfigure(0, weight=1)

        self.message = ttk.Label(frame, text="Choose a start and an end, then press Find route.",
                                 wraplength=380, justify="left")
        self.message.grid(row=0, column=0, sticky="w")

        ttk.Label(frame, text="Places on the path").grid(row=1, column=0, sticky="w", pady=(12, 0))
        self.path_list = tk.Listbox(frame, height=9, width=36)
        self.path_list.grid(row=2, column=0, sticky="w")

        self.distance_label = ttk.Label(frame, text="Total distance: -")
        self.distance_label.grid(row=3, column=0, sticky="w", pady=(10, 0))
        self.time_label = ttk.Label(frame, text="Total travel time: -")
        self.time_label.grid(row=4, column=0, sticky="w")
        self.algorithm_label = ttk.Label(frame, text="Algorithm chosen by Prolog: -")
        self.algorithm_label.grid(row=5, column=0, sticky="w")

    def clear_results(self):
        self.path_list.delete(0, tk.END)
        self.distance_label.config(text="Total distance: -")
        self.time_label.config(text="Total travel time: -")
        self.algorithm_label.config(text="Algorithm chosen by Prolog: -")

    def on_find(self):
        start = self.start_box.get()
        end = self.end_box.get()
        self.clear_results()

        if not start or not end:
            self.message.config(text="Please choose both a start and an end.")
            return
        if start == end:
            self.message.config(text="The start and the end are the same place.")
            return

        avoid = [key for key, var in self.avoid_vars.items() if var.get()]
        if "closed" not in avoid:
            avoid.append("allow_closed")
        result = find_route(start, end, self.metric.get(), avoid)

        if result is None:
            self.message.config(
                text="No path is available from %s to %s with these choices."
                     % (start, end))
            return

        path, km, mins = result
        self.message.config(text="Route found from %s to %s." % (start, end))
        for step, place in enumerate(path, start=1):
            self.path_list.insert(tk.END, "%d. %s" % (step, place))
        self.distance_label.config(text="Total distance: %s km" % km)
        self.time_label.config(text="Total travel time: %s minutes" % mins)
        self.algorithm_label.config(
            text="Algorithm chosen by Prolog: %s" % get_algorithm(self.metric.get()))


if __name__ == "__main__":
    window = tk.Tk()
    PathFinderApp(window)
    window.mainloop()

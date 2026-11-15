"""
Path-Finder for Rural Roads - Python interface (GUI)

This program is only the interface. The road network and the path-finding
algorithm live in the Prolog file. Python asks Prolog for the list of places,
sends the user's choices, and shows the answer. The link to Prolog is in
prolog_link.py (keep the two files in the same folder).
"""

import tkinter as tk
from tkinter import ttk, messagebox

from prolog_link import PrologError, find_route, get_places


class PathFinderApp:
    """The main window: choices on the left, results on the right."""

    def __init__(self, root):
        self.root = root
        self.ready = False          # becomes True only if Prolog answered
        root.title("Path-Finder for Rural Roads")
        root.geometry("760x430")

        try:
            self.places = get_places()
        except PrologError as err:
            messagebox.showerror("Prolog problem", str(err))
            root.destroy()
            return

        self.build_choices()
        self.build_results()
        self.ready = True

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
        # Closed, severely damaged and rainy-season roads are already left
        # out by rules.pl, so they are not offered here.
        choices = [("unpaved", "Unpaved roads"),
                   ("broken_cisterns", "Roads with broken cisterns"),
                   ("deep_potholes", "Roads with deep potholes"),
                   ("falling_rocks", "Roads with falling rocks")]
        for row, (key, label) in enumerate(choices, start=8):
            var = tk.BooleanVar(value=False)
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

    def clear_results(self):
        self.path_list.delete(0, tk.END)
        self.distance_label.config(text="Total distance: -")
        self.time_label.config(text="Total travel time: -")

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
        try:
            result = find_route(start, end, self.metric.get(), avoid)
        except PrologError as err:
            self.message.config(text="Something went wrong talking to Prolog.")
            messagebox.showerror("Prolog problem", str(err))
            return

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


if __name__ == "__main__":
    window = tk.Tk()
    app = PathFinderApp(window)
    if app.ready:               # window was already closed if Prolog failed
        window.mainloop()

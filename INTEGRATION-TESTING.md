# System Integration Testing — Rural Road Network

How the three parts were tested together, every defect that testing found, and
how each one was fixed.

```
xvfb-run -a python3 -m unittest test_roads test_integration -v
```

**Result: 46 tests, all passing** (17 P1 unit tests + 29 integration tests).
On Windows, drop `xvfb-run -a`.

---

## 1. What was integrated

| Part | Files | Role |
|---|---|---|
| P1 | `roads.pl`, `rules.pl`, `roads.py` | Road facts, inference rules, admin program |
| P2 | `pathfinder.pl`, `prolog_link.py`, `cli.py` | Dijkstra routing, Python↔Prolog bridge, text front end |
| P3 | `pathfinder_gui.py` | Tkinter front end |

The chain under test:

```
roads.py (admin edits)
   -> roads.pl (facts)
      -> rules.pl (connected/4, +5 rule, closures)
         -> pathfinder.pl (Dijkstra, avoid filters)
            -> prolog_link.py (the bridge)
               -> cli.py  /  pathfinder_gui.py
```

Before this work, `test_roads.py` tested P1 alone. Nothing tested the seams —
which is where every defect below was hiding.

## 2. How the tests work

`test_integration.py` copies the whole project into a temp folder and points
P1 and P2 at the copy, so **no test can touch the real `roads.pl`**. Same
pattern the existing `test_roads.py` uses.

Routes are not compared against hand-written expected answers. The test builds
its oracle from P1's own `dump_edges` output, then brute-forces every simple
path. A route is accepted only if:

- every leg is an edge `rules.pl` agrees exists, and
- no cheaper route exists by the chosen metric.

So P2 cannot pass by inventing an edge, losing one, or returning a route that
is merely valid instead of optimal.

The GUI is tested as a **real Tk window** under `xvfb-run`: the test sets the
combo boxes, calls `on_find()`, and reads the listbox and labels back.

## 3. The test cases

### A. P1 → P2 data handoff

| # | Test | What it proves |
|---|---|---|
| A1 | `test_a1_places_match_the_facts` | The place list the front ends show is exactly the places in `roads.pl`, including a place only touched by a closed road |
| A2 | `test_a2_routes_only_use_edges_p1_agrees_exist` | P2 never routes over an edge `rules.pl` denies |
| A3 | `test_a3_closing_a_road_removes_it_from_routes_at_once` | An admin closure takes effect on the very next route query — nothing is cached |
| A4 | `test_a4_rainy_season_closes_seasonal_roads_for_routing` | Switching the season to `rainy` removes the seasonal roads from routing |

### B. Routing correctness over the real facts

| # | Test | What it proves |
|---|---|---|
| B5 | `test_b5_shortest_distance_is_really_shortest` | Three trips: the route returned is the cheapest by km, checked against the brute-force oracle |
| B6 | `test_b6_fastest_route_totals_include_the_plus_five_once` | The fastest route is optimal by minutes, and its total equals the sum of its legs — so the +5 delay is counted once per road, never twice |
| B7 | `test_b7_one_way_roads_are_not_driven_backwards` | A one-way road appears in one direction only, and no route uses it in reverse |
| B8 | `test_b8_unreachable_pair_is_no_path_not_an_error` | Lawrence Tavern (reachable only by a closed road) returns "no path", not a crash |
| B9 | `test_b9_each_avoid_option_removes_those_roads` | Each of the four avoid options actually removes roads with that trait |
| B9b | `test_b9b_inferred_deep_potholes_are_avoided_too` | A 4-inch pothole that is **not** stored as a condition is still avoided — the inference in `rules.pl` reaches the routing filter |
| B9c | `test_b9c_one_road_per_pair_is_enforced_by_p1` | Pins the assumption `pathfinder.pl` relies on (see defect 6) |
| B10 | `test_b10_all_avoids_at_once_still_answers` | All four avoids at once gives a route or a clean "no path", never a Prolog error |

### C. P2 → P3 protocol

| # | Test | What it proves |
|---|---|---|
| C11 | `test_c11_find_route_shape` | `find_route` returns `(list of place names, km, mins)`, display-ready |
| C11b | `test_c11b_unexpected_prolog_output_raises` | Output the bridge cannot parse raises `PrologError` instead of returning an empty path |
| C11c | `test_c11c_both_front_ends_show_the_same_numbers` | A fractional distance (7.5 km) reads the same in the CLI and the GUI |
| C12 | `test_c12_broken_data_is_a_prolog_error_not_no_route` | A syntax error in `roads.pl` is reported as a Prolog problem, not as "no route available" |
| C12b | `test_c12b_bad_metric_is_rejected_at_the_bridge` | An unknown metric is a clear error, not a silent "no route" |
| C13 | `test_c13_apostrophe_in_a_place_name_round_trips` | "Mary's Town" survives `roads.py` quoting → `roads.pl` → Prolog → the bridge → a working route |
| C14 | `test_c14_empty_network_is_not_an_error` | A network with no roads is handled, not treated as a failure |

### D. P3 GUI, real window

| # | Test | What it proves |
|---|---|---|
| D15 | `test_d15_window_shows_the_same_route_the_bridge_returns` | The listbox stops and the distance/time labels match what `find_route` returned |
| D16 | `test_d16_same_place_twice_is_refused_without_calling_prolog` | The start = end guard works and no Prolog call is made |
| D17 | `test_d17_no_prolog_closes_cleanly` | With Prolog missing, the window reports it and closes; no traceback |

### E. Whole-system smoke

| # | Test | What it proves |
|---|---|---|
| E18 | `test_e18_cli_prints_a_route_from_piped_input` | A full `cli.py` session over piped input prints a route block |
| E19 | `test_e19_cli_admin_menu_launches_the_p1_program` | The CLI's administrator menu item really launches `roads.py` |

### F. SWI-Prolog not installed or not on PATH

| # | Test | What it proves |
|---|---|---|
| F20 | `test_f20_locator_prefers_the_swipl_variable` | The `SWIPL` environment variable overrides everything |
| F20b | `test_f20b_locator_finds_a_windows_install_off_path` | A Windows install that is not on PATH is still found |
| F21 | `test_f21_bridge_explains_instead_of_raising_filenotfound` | `get_places` and `find_route` raise `PrologError` carrying the install instructions |
| F22 | `test_f22_admin_program_exits_with_a_message_not_a_traceback` | `roads.py` exits with the message; stderr has no traceback |
| F23 | `test_f23_cli_keeps_running_with_no_prolog` | `cli.py` reports it and still exits cleanly (code 0) |

---

## 4. Errors found, and the fix for each

### Defect 1 — `FileNotFoundError` in Thonny on Windows

**Symptom.** Every program crashed with a `FileNotFoundError` traceback
(`[WinError 2] The system cannot find the file specified`).

**Cause.** The Windows SWI-Prolog installer does not add `swipl` to PATH
unless you tick the box, so `subprocess.run(["swipl", ...])` could not start.
Each of the three files looked for Prolog differently — `roads.py` used
`shutil.which("swipl")`, `prolog_link.py` had a hardcoded `PROLOG_EXE = "swipl"`
that each teammate was expected to hand-edit — and two of them let the raw
`OSError` escape.

**Fix.** One locator, `find_swipl()` in `roads.py`, used by every program.
It checks, in order: the `SWIPL` environment variable, then PATH (`swipl` and
`swipl.exe`), then the usual Windows install folders
(`C:\Program Files\swipl\bin\swipl.exe`, the `(x86)` and `LOCALAPPDATA`
variants, `C:\swipl\`, plus a glob for versioned folders). When nothing is
found, all three programs print the same message:

```
SWI-Prolog was not found.
Install it from https://www.swi-prolog.org/download
On Windows, tick 'Add swipl to the system PATH' during setup, or
set the SWIPL environment variable to the full path of swipl.exe.
```

`roads.py` exits with it, `cli.py` shows it and keeps its menu running, the GUI
shows it in a dialog and closes cleanly. `prolog_link.PROLOG_EXE` is now an
override (default `None`), so nobody has to edit the source any more.

**Tests:** F20, F20b, F21, F22, F23, D17.

### Defect 2 — A broken `roads.pl` was reported as "no route available"

**Cause.** Prolog skips a clause it cannot parse, writes the error to stderr,
and carries on with the rest. `prolog_link.run_prolog` read only stdout, so a
corrupted data file looked exactly like a missing route — the one thing its
own docstring promised would never happen.

**Fix.** `run_prolog` now fails with `PrologError` if the exit status is
non-zero or stderr mentions an error or warning — the same rule `roads.py`
already applied in `query_prolog`. The two parts now agree.

**Test:** C12.

### Defect 3 — An unknown metric also showed as "no route"

**Cause.** `find_route` interpolated `metric` straight into the Prolog goal.
`cost_of/4` only knows `distance` and `time`, so any other word made the goal
fail and the bridge printed `NOPATH`. A programming mistake was displayed to
the user as a routing answer.

**Fix.** `find_route` checks the metric against `METRICS = ("distance", "time")`
and raises `PrologError` naming the valid options.

**Test:** C12b.

### Defect 4 — An empty network crashed the front ends

**Cause.** `gui_places` used `setof/3`, which **fails** on an empty network
rather than returning an empty list. The goal failed, Prolog printed nothing,
and the bridge reported "Prolog gave no answer."

**Fix.** `gui_places` uses `findall/3` + `sort/2`, so an empty network prints
nothing and succeeds. `get_places` accepts empty output; the CLI and the GUI
say "There are no roads yet."

**Test:** C14.

### Defect 5 — The CLI and the GUI printed different numbers for the same trip

**Cause.** `cli.py` had a `number()` helper that trimmed a trailing `.0`; the
GUI printed the raw string from Prolog. The same trip read `17 km` in one front
end and `17.0 km` in the other.

**Fix.** `number()` moved into `prolog_link.py`, which now returns display-ready
values. `cli.py` imports it instead of keeping its own copy. One formatter, two
front ends.

**Test:** C11c.

### Defect 6 — Avoid filters are keyed on the place pair, not the edge

**Cause.** `road_traits/4` in `pathfinder.pl` looks up a road's type and
conditions by its two place names. If two facts ever existed for the same pair,
the filter could read the traits of the wrong road.

**Fix.** This is safe today because `roads.py` refuses to add a second road for
a pair (`find_road` matches either direction). That assumption is now written
down as a `shortcut:` comment in `pathfinder.pl` and pinned by a test, so if
duplicate facts ever become legal, the test fails and points at the filter.

**Test:** B9c.

### Defect 7 — Two divergent GUI entry points

**Cause.** `gui.py` was an older copy of `pathfinder_gui.py` carrying its own
`run_prolog` and `find_route`, with no `PrologError` handling and a
`find_route` that returned an empty path instead of raising on bad output.
Which file a marker happened to run changed the program's behaviour.

**Fix.** `gui.py` deleted. `pathfinder_gui.py` is the GUI; it uses
`prolog_link.py` like `cli.py` does.

---

## 5. What was not tested

- `roads.py`'s interactive menus beyond one scripted end-to-end run.
- The Windows branch of `find_swipl()` on a real Windows machine — the default
  install paths are exercised with a stubbed path list on Linux, so a real
  Windows run is still the only proof those paths are right.
- Branch P4 (empty).

## 6. Files changed

| File | Change |
|---|---|
| `test_integration.py` | **New.** 29 integration tests. |
| `roads.py` | Added `find_swipl()` and the shared `NO_PROLOG` message; `query_prolog` uses them. |
| `prolog_link.py` | Uses `find_swipl()`; fails on Prolog load errors; validates the metric; owns `number()`; tolerates an empty network. |
| `pathfinder.pl` | `gui_places` uses `findall`+`sort`; `shortcut:` note on the avoid lookup. |
| `cli.py` | Imports `number` instead of duplicating it; empty-network guard; guards the admin launch. |
| `pathfinder_gui.py` | Empty-network message. |
| `gui.py` | **Deleted** (stale duplicate). |
| `README.md` | How to run the integration suite. |
| `roads.pl`, `rules.pl`, `test_roads.py` | Unchanged — all 17 original tests still pass. |

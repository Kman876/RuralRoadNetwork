# Rural Road Network

Prolog reads the data and does all the reasoning. Python handles admin input, validation and saving.

```
python3 cli.py            # main menu: find a route or admin (needs swipl on PATH)
python3 pathfinder_gui.py # route finder window
python3 gui.py            # route finder window (P2 version)
python3 roads.py          # admin only
swipl pathfinder.pl       # Prolog directly
```

| File | Role |
|---|---|
| `roads.pl` | Facts: `road/10` + `current_season/1`. Rewritten after every change. |
| `rules.pl` | Rules: bidirectional, +5, hazard inference, closures, `why/3`. |
| `roads.py` | Admin menu, validation, save. |
| `pathfinder.pl` | P2: Dijkstra route search over `connected/4`, avoid options. |
| `gui.py` | P2: Tkinter route finder. |
| `prolog_link.py` | P3: calls `pathfinder.pl` from Python. |
| `cli.py` | P3: text menu (route search + admin). |
| `pathfinder_gui.py` | P3: Tkinter route finder using `prolog_link.py`. |
| `test_roads.py` | P1 unit tests on a temp copy: `python3 -m unittest test_roads -v`. |
| `test_integration.py` | P1->P2->P3 system integration tests: `xvfb-run -a python3 -m unittest test_integration -v`. |
| `INTEGRATION-TESTING.md` | Test cases, defects found and fixes. |

## Spec to code

| Requirement | Where |
|---|---|
| Graph: towns = nodes, roads = edges | `road/10` facts, `connected/4` in rules.pl |
| Distance, type, condition, time, status | `road/10` fields |
| One-way roads | `Direction` field (`one_way` / `two_way`) |
| Bidirectional rule | `connected/4` second clause (reverse only for `two_way`) |
| Auto +5 min (cisterns / deep potholes) | `travel_time/3` |
| Potholes over 3 inches = deep | `pothole_condition/2` |
| Blocked roads | `Status = closed`, `closure_reason/4` |
| Severely damaged roads | auto-closed by `closure_reason/4` |
| Seasonally blocked roads | `Seasonal = rainy` + `current_season/1` |
| Falling rocks | `warning/2` (open, flagged) |
| Hardcoded start data | the 13 roads shipped in `roads.pl` |
| Admin add / update, validated | `edit_road`, `ask_fields`, `validate_road` |
| Saved to .pl, reloaded on start | `save_roads` and `load_roads` via swipl |
| User input used in result | `edit_road` prints before/now from Prolog |

## Interface for routing (Coley)

Use only `connected(From, To, Km, Mins)`. It returns open edges only, both directions for two-way roads, with Mins already including the +5. Do not read `road/10` directly.

## Design decisions (to confirm with the lecturer)

1. The +5 is derived at read time and added once per road. The stored time is the base time, so repeated updates never add it twice. This is also why the brief's C→D (12 min, deep potholes) shows 17.
2. Severely damaged roads close automatically. Falling rocks is a warning only. Neither gets +5, because the brief lists only cisterns and potholes for that.
3. "AI" here means a rule-based expert system. Prolog infers conditions, delays and closures from the facts, and `why/3` (one `reason/5` clause per rule) explains each conclusion.

## Demo script

1. `3` Add road: `Bull Bay` to `Yallahs`, 12 km, 20 min, conditions `0`, pothole `4`, one-way. Output shows "inferred deep_potholes ... +5 min" and 25 min.
2. `4` Update `Half Way Tree` to `Constant Spring` with conditions `1,3`. Output shows before 12 min, open, then now 17 min, closed.
3. `6` Set season to rainy. Papine to Gordon Town and Gordon Town to Mavis Bank close.
4. `7` Quit, run again, `1` List. All changes are still there.
5. `2` Connections: Cross Roads to Downtown Kingston is missing (one-way).

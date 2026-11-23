"""System integration tests: P1 facts/rules -> P2 routing -> P3 front ends.

Run:  xvfb-run -a python3 -m unittest test_integration -v

Every test runs against a temp copy of the project, so roads.pl is never
touched. The oracle for routing is rules.pl's own dump_edges output, so a
route is only accepted if it is built from edges P1 agrees exist.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from itertools import permutations

import cli
import prolog_link
import roads

PROJECT = os.path.dirname(os.path.abspath(__file__))


class Chain(unittest.TestCase):
    """Base: a temp copy of the whole project, with P1 and P2 pointed at it."""

    FILES = ("roads.pl", "rules.pl", "pathfinder.pl", "roads.py")

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        for name in self.FILES:
            shutil.copy(os.path.join(PROJECT, name), self.tmp)
        self.saved_p1 = (roads.HERE, roads.ROADS_FILE, roads.RULES_FILE)
        self.saved_p2 = (prolog_link.FOLDER, prolog_link.PROLOG_FILE,
                         prolog_link.PROLOG_EXE)
        roads.HERE = self.tmp
        roads.ROADS_FILE = os.path.join(self.tmp, "roads.pl")
        roads.RULES_FILE = os.path.join(self.tmp, "rules.pl")
        prolog_link.FOLDER = self.tmp
        prolog_link.PROLOG_FILE = os.path.join(self.tmp, "pathfinder.pl")

    def tearDown(self):
        roads.HERE, roads.ROADS_FILE, roads.RULES_FILE = self.saved_p1
        (prolog_link.FOLDER, prolog_link.PROLOG_FILE,
         prolog_link.PROLOG_EXE) = self.saved_p2
        shutil.rmtree(self.tmp)

    # ---------------------------------------------------------- the oracle

    def edges(self):
        """{(from, to): (km, mins)} straight from rules.pl's connected/4."""
        return {(f, t): (float(km), float(m))
                for f, t, km, m in roads.query_prolog("dump_edges")}

    def traits(self):
        """{(from, to): (type, {conditions})} including inferred deep_potholes."""
        out = {}
        rows, _ = roads.load_roads()
        for r in rows:
            conds = set(r["conditions"])
            if r["pothole_inches"] > 3:
                conds.add("deep_potholes")
            out[(r["source"], r["dest"])] = (r["type"], conds)
            if r["direction"] == "two_way":
                out[(r["dest"], r["source"])] = (r["type"], conds)
        return out

    def best(self, start, end, metric, avoid=()):
        """Cheapest route by brute force over every simple path. None if none."""
        edges, traits = self.edges(), self.traits()
        if avoid:
            edges = {e: v for e, v in edges.items()
                     if not self.blocked(traits.get(e, ("paved", set())), avoid)}
        places = {p for e in edges for p in e}
        places.discard(start)
        places.discard(end)
        others = sorted(places)
        index = 0 if metric == "distance" else 1
        best = None
        for size in range(len(others) + 1):
            for middle in permutations(others, size):
                path = (start,) + middle + (end,)
                legs = [edges.get(pair) for pair in zip(path, path[1:])]
                if any(leg is None for leg in legs):
                    continue
                km = sum(leg[0] for leg in legs)
                mins = sum(leg[1] for leg in legs)
                cost = (km, mins)[index]
                if best is None or cost < best[0]:
                    best = (cost, list(path), km, mins)
        return None if best is None else best[1:]

    @staticmethod
    def blocked(trait, avoid):
        kind, conds = trait
        return any(a == kind or a in conds for a in avoid)

    def set_road(self, a, b, **fields):
        """Edit one road through P1's own save path, as the admin menu does."""
        rows, season = roads.load_roads()
        road = roads.find_road(rows, a, b)
        self.assertIsNotNone(road, "fixture road %s-%s is missing" % (a, b))
        road.update(fields)
        self.assertEqual(roads.validate_road(road), [])
        roads.save_roads(rows, season)


# ------------------------------------------------------- A. P1 -> P2 handoff

class DataHandoff(Chain):
    def test_a1_places_match_the_facts(self):
        rows, _ = roads.load_roads()
        expected = sorted({p for r in rows for p in (r["source"], r["dest"])})
        self.assertEqual(prolog_link.get_places(), expected)
        # a place only touched by a closed road is still offered
        self.assertIn("Lawrence Tavern", expected)

    def test_a2_routes_only_use_edges_p1_agrees_exist(self):
        edges = self.edges()
        result = prolog_link.find_route("Bull Bay", "Mavis Bank", "time", [])
        self.assertIsNotNone(result)
        path = result[0]
        for pair in zip(path, path[1:]):
            self.assertIn(pair, edges, "P2 routed over an edge rules.pl denies")

    def test_a3_closing_a_road_removes_it_from_routes_at_once(self):
        before = prolog_link.find_route("Papine", "Mavis Bank", "distance", [])
        self.assertIsNotNone(before)
        self.set_road("Papine", "Gordon Town", status="closed")
        self.assertIsNone(prolog_link.find_route("Papine", "Mavis Bank",
                                                 "distance", []))

    def test_a4_rainy_season_closes_seasonal_roads_for_routing(self):
        self.assertIsNotNone(prolog_link.find_route("Papine", "Mavis Bank",
                                                    "time", []))
        rows, _ = roads.load_roads()
        roads.save_roads(rows, "rainy")          # what set_season writes
        self.assertIsNone(prolog_link.find_route("Papine", "Mavis Bank",
                                                 "time", []))


# ------------------------------------------------- B. routing over real facts

class Routing(Chain):
    def assert_matches_oracle(self, start, end, metric, avoid=()):
        result = prolog_link.find_route(start, end, metric, list(avoid))
        expected = self.best(start, end, metric, avoid)
        if expected is None:
            self.assertIsNone(result)
            return None
        self.assertIsNotNone(result, "Prolog found no route but one exists")
        path, km, mins = result
        exp_path, exp_km, exp_mins = expected
        index = 0 if metric == "distance" else 1
        self.assertEqual((float(km), float(mins))[index],
                         (exp_km, exp_mins)[index],
                         "not the cheapest route: got %s, best is %s"
                         % (path, exp_path))
        self.assertEqual(path[0], start)
        self.assertEqual(path[-1], end)
        return result

    def test_b5_shortest_distance_is_really_shortest(self):
        for start, end in (("Bull Bay", "Mavis Bank"),
                           ("Half Way Tree", "Stony Hill"),
                           ("Downtown Kingston", "Constant Spring")):
            with self.subTest(trip=(start, end)):
                self.assert_matches_oracle(start, end, "distance")

    def test_b6_fastest_route_totals_include_the_plus_five_once(self):
        edges = self.edges()
        result = self.assert_matches_oracle("Bull Bay", "Mavis Bank", "time")
        path, _, mins = result
        legs = sum(edges[pair][1] for pair in zip(path, path[1:]))
        self.assertEqual(float(mins), legs)

    def test_b7_one_way_roads_are_not_driven_backwards(self):
        edges = self.edges()
        self.assertIn(("Downtown Kingston", "Cross Roads"), edges)
        self.assertNotIn(("Cross Roads", "Downtown Kingston"), edges)
        result = prolog_link.find_route("Half Way Tree", "Harbour View",
                                        "distance", [])
        self.assertIsNotNone(result)
        for pair in zip(result[0], result[0][1:]):
            self.assertIn(pair, edges)

    def test_b8_unreachable_pair_is_no_path_not_an_error(self):
        self.assertIsNone(prolog_link.find_route("Bull Bay", "Lawrence Tavern",
                                                 "distance", []))

    def test_b9_each_avoid_option_removes_those_roads(self):
        traits = self.traits()
        for avoid in ("unpaved", "broken_cisterns", "deep_potholes",
                      "falling_rocks"):
            with self.subTest(avoid=avoid):
                result = prolog_link.find_route("Bull Bay", "Mavis Bank",
                                                "distance", [avoid])
                expected = self.best("Bull Bay", "Mavis Bank", "distance",
                                     (avoid,))
                if expected is None:
                    self.assertIsNone(result)
                    continue
                self.assertIsNotNone(result)
                for pair in zip(result[0], result[0][1:]):
                    self.assertFalse(self.blocked(traits[pair], (avoid,)),
                                     "route kept a %s road" % avoid)

    def test_b9b_inferred_deep_potholes_are_avoided_too(self):
        # 4 in deep but deep_potholes is NOT in the stored condition list
        self.set_road("Harbour View", "Bull Bay", pothole_inches=4.0)
        rows, _ = roads.load_roads()
        row = roads.find_road(rows, "Harbour View", "Bull Bay")
        self.assertNotIn("deep_potholes", row["conditions"])
        result = prolog_link.find_route("Bull Bay", "Cross Roads", "distance",
                                        ["deep_potholes"])
        self.assertIsNone(result, "inferred deep potholes were not avoided")

    def test_b9c_one_road_per_pair_is_enforced_by_p1(self):
        # pathfinder.pl looks up avoid traits by place pair, so a second fact
        # for the same pair would make the filter read the wrong road.
        rows, _ = roads.load_roads()
        pairs = [frozenset((r["source"], r["dest"])) for r in rows]
        self.assertEqual(len(pairs), len(set(pairs)))
        self.assertIsNotNone(roads.find_road(rows, "Bull Bay", "Harbour View"),
                             "find_road must match a pair in either direction")

    def test_b10_all_avoids_at_once_still_answers(self):
        result = prolog_link.find_route(
            "Bull Bay", "Mavis Bank", "time",
            ["unpaved", "broken_cisterns", "deep_potholes", "falling_rocks"])
        self.assertIsNone(result)          # Mavis Bank is only reached unpaved
        self.assertIsNotNone(prolog_link.find_route(
            "Bull Bay", "Cross Roads", "time",
            ["unpaved", "broken_cisterns", "deep_potholes", "falling_rocks"]))


# ------------------------------------------------------- C. P2 -> P3 protocol

class Protocol(Chain):
    def test_c11_find_route_shape(self):
        result = prolog_link.find_route("Bull Bay", "Papine", "distance", [])
        path, km, mins = result
        self.assertIsInstance(path, list)
        self.assertTrue(all(isinstance(p, str) for p in path))
        self.assertEqual(cli.number(km), km, "km should arrive display-ready")
        self.assertEqual(cli.number(mins), mins)

    def test_c11b_unexpected_prolog_output_raises(self):
        real = prolog_link.run_prolog
        prolog_link.run_prolog = lambda *a, **k: ["surprise"]
        self.addCleanup(setattr, prolog_link, "run_prolog", real)
        with self.assertRaises(prolog_link.PrologError):
            prolog_link.find_route("Bull Bay", "Papine", "distance", [])

    def test_c11c_both_front_ends_show_the_same_numbers(self):
        self.set_road("Harbour View", "Bull Bay", km=7.5)
        path, km, mins = prolog_link.find_route("Bull Bay", "Downtown Kingston",
                                               "distance", [])
        self.assertEqual(km, "16.5")          # not "16.5000" or "16.5 "
        self.assertEqual(cli.number(km), km)  # CLI would not reformat it
        self.assertEqual(mins, cli.number(mins))

    def test_c12_broken_data_is_a_prolog_error_not_no_route(self):
        with open(os.path.join(self.tmp, "roads.pl"), "a") as fh:
            fh.write("\nroad('Oops', 'Oops'\n")        # unclosed term
        with self.assertRaises(prolog_link.PrologError):
            prolog_link.find_route("Bull Bay", "Papine", "distance", [])

    def test_c12b_bad_metric_is_rejected_at_the_bridge(self):
        with self.assertRaises(prolog_link.PrologError):
            prolog_link.find_route("Bull Bay", "Papine", "cheapest", [])

    def test_c13_apostrophe_in_a_place_name_round_trips(self):
        rows, season = roads.load_roads()
        rows.append({"source": "Bull Bay", "dest": "Mary's Town", "km": 4.0,
                     "mins": 10, "type": "paved", "conditions": [],
                     "pothole_inches": 0.0, "status": "open",
                     "direction": "two_way", "seasonal": "none"})
        self.assertEqual(roads.validate_road(rows[-1]), [])
        roads.save_roads(rows, season)
        self.assertIn("Mary's Town", prolog_link.get_places())
        result = prolog_link.find_route("Mary's Town", "Harbour View",
                                        "distance", [])
        self.assertIsNotNone(result)
        self.assertEqual(result[0][0], "Mary's Town")

    def test_c14_empty_network_is_not_an_error(self):
        roads.save_roads([], "dry")
        self.assertEqual(prolog_link.get_places(), [])


# ----------------------------------------------------------- D. P3 real GUI

@unittest.skipIf(os.name == "posix" and not os.environ.get("DISPLAY"),
                 "needs a display: run under xvfb-run")
class Gui(Chain):
    def app(self):
        import tkinter as tk
        import pathfinder_gui
        self.root = tk.Tk()
        self.addCleanup(self.root.destroy)
        return pathfinder_gui.PathFinderApp(self.root)

    def test_d15_window_shows_the_same_route_the_bridge_returns(self):
        app = self.app()
        self.assertTrue(app.ready)
        app.start_box.set("Bull Bay")
        app.end_box.set("Mavis Bank")
        app.metric.set("time")
        app.on_find()
        path, km, mins = prolog_link.find_route("Bull Bay", "Mavis Bank",
                                                "time", [])
        shown = [app.path_list.get(i) for i in range(app.path_list.size())]
        self.assertEqual(shown, ["%d. %s" % (i, p)
                                 for i, p in enumerate(path, 1)])
        self.assertEqual(app.distance_label.cget("text"),
                         "Total distance: %s km" % km)
        self.assertEqual(app.time_label.cget("text"),
                         "Total travel time: %s minutes" % mins)

    def test_d16_same_place_twice_is_refused_without_calling_prolog(self):
        app = self.app()
        app.start_box.set("Papine")
        app.end_box.set("Papine")
        app.on_find()
        self.assertEqual(app.path_list.size(), 0)
        self.assertIn("same place", app.message.cget("text"))

    def test_d17_no_prolog_closes_cleanly(self):
        prolog_link.PROLOG_EXE = os.path.join(self.tmp, "no-such-swipl.exe")
        import tkinter as tk
        import pathfinder_gui
        root = tk.Tk()
        pathfinder_gui.messagebox.showerror = lambda *a, **k: None
        app = pathfinder_gui.PathFinderApp(root)
        self.assertFalse(app.ready)


# ------------------------------------------------------ E. whole-system smoke

class MissingProlog(Chain):
    """What every entry point does when SWI-Prolog is not on PATH.
    This is the Thonny-on-Windows case: a bare 'swipl' raises WinError 2."""

    def no_swipl_env(self):
        env = dict(os.environ)
        env["PATH"] = self.tmp            # a folder with no swipl in it
        env.pop("SWIPL", None)
        env["SYSTEMROOT"] = os.environ.get("SYSTEMROOT", "")
        return env

    def test_f20_locator_prefers_the_swipl_variable(self):
        fake = os.path.join(self.tmp, "my-swipl")
        open(fake, "w").close()
        self.addCleanup(os.environ.pop, "SWIPL", None)
        os.environ["SWIPL"] = fake
        self.assertEqual(roads.find_swipl(), fake)
        os.environ["SWIPL"] = os.path.join(self.tmp, "does-not-exist")
        self.assertIsNotNone(roads.find_swipl())   # falls back to PATH

    def test_f20b_locator_finds_a_windows_install_off_path(self):
        fake = os.path.join(self.tmp, "swipl.exe")
        open(fake, "w").close()
        saved = (roads.WINDOWS_GUESSES, os.environ.get("PATH"))
        self.addCleanup(setattr, roads, "WINDOWS_GUESSES", saved[0])
        self.addCleanup(os.environ.__setitem__, "PATH", saved[1])
        roads.WINDOWS_GUESSES = (fake,)
        os.environ["PATH"] = os.path.join(self.tmp, "empty")
        os.environ.pop("SWIPL", None)
        self.assertEqual(roads.find_swipl(), fake)

    def test_f21_bridge_explains_instead_of_raising_filenotfound(self):
        prolog_link.PROLOG_EXE = os.path.join(self.tmp, "no-such-swipl.exe")
        for call in (prolog_link.get_places,
                     lambda: prolog_link.find_route("Bull Bay", "Papine",
                                                    "distance", [])):
            with self.subTest(call=call):
                with self.assertRaises(prolog_link.PrologError) as caught:
                    call()
                self.assertIn("swi-prolog.org", str(caught.exception).lower())

    def test_f22_admin_program_exits_with_a_message_not_a_traceback(self):
        proc = subprocess.run([sys.executable, os.path.join(PROJECT, "roads.py")],
                              input="7\n", capture_output=True, text=True,
                              cwd=PROJECT, env=self.no_swipl_env(), timeout=120)
        self.assertNotIn("Traceback", proc.stderr)
        self.assertIn("SWI-Prolog was not found", proc.stdout + proc.stderr)

    def test_f23_cli_keeps_running_with_no_prolog(self):
        proc = subprocess.run([sys.executable, os.path.join(PROJECT, "cli.py")],
                              input="1\n3\n", capture_output=True, text=True,
                              cwd=PROJECT, env=self.no_swipl_env(), timeout=120)
        self.assertNotIn("Traceback", proc.stderr)
        self.assertIn("SWI-Prolog was not found", proc.stdout)
        self.assertEqual(proc.returncode, 0)


class Smoke(Chain):
    def test_e18_cli_prints_a_route_from_piped_input(self):
        keys = "1\nBull Bay\nMavis Bank\n2\n\n3\n"
        proc = subprocess.run([sys.executable, os.path.join(PROJECT, "cli.py")],
                              input=keys, capture_output=True, text=True,
                              cwd=PROJECT, timeout=120)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("ROUTE FOUND", proc.stdout)
        self.assertIn("Mavis Bank", proc.stdout)
        self.assertIn("Total time", proc.stdout)

    def test_e19_cli_admin_menu_launches_the_p1_program(self):
        proc = subprocess.run([sys.executable, os.path.join(PROJECT, "cli.py")],
                              input="2\n7\n3\n", capture_output=True, text=True,
                              cwd=PROJECT, timeout=120)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("Rural Road Network Admin", proc.stdout)


if __name__ == "__main__":
    unittest.main()

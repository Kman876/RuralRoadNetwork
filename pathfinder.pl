/* ==========================================================
   Path-Finder for Rural Roads (Prolog side)
   Part 3: path-finding rules (Dijkstra)
   ========================================================== */

:- dynamic road/7.
:- dynamic oneway/2.

/* ----------------------------------------------------------
   FACTS (sample data - the group's data file replaces these)
   road(Source, Destination, Km, Mins, Type, Condition, Status)
   Type      : paved | unpaved
   Condition : none | broken_cistern | deep_pothole
   Status    : open | closed
   oneway(From, To): the road can only be driven From -> To.
   ---------------------------------------------------------- */
road(a, b, 5, 10, paved,   none,           open).
road(b, c, 3, 15, unpaved, broken_cistern, open).
road(c, d, 7, 12, paved,   deep_pothole,   closed).
road(a, e, 4, 12, unpaved, none,           open).
road(e, d, 6, 14, paved,   none,           open).
road(b, f, 2,  6, paved,   none,           open).
road(f, d, 9, 11, paved,   none,           open).
road(e, g, 3,  9, unpaved, deep_pothole,   open).
road(g, d, 2,  5, paved,   none,           open).

oneway(f, d).

/* ----------------------------------------------------------
   RULES
   ---------------------------------------------------------- */

/* edge/7: a road that can be driven from X to Y.
   A road works both ways unless it is marked oneway. */
edge(X, Y, Km, Mins, Type, Cond, Status) :-
    road(X, Y, Km, Mins, Type, Cond, Status).
edge(X, Y, Km, Mins, Type, Cond, Status) :-
    road(Y, X, Km, Mins, Type, Cond, Status),
    \+ oneway(Y, X).

/* A road with broken cisterns or deep potholes takes 5 extra minutes. */
travel_time(Mins, none, Mins).
travel_time(Mins, broken_cistern, Total) :- Total is Mins + 5.
travel_time(Mins, deep_pothole,   Total) :- Total is Mins + 5.

/* avoided/4: true when the road breaks one of the chosen "avoid" rules. */
avoided(Avoid, unpaved, _, _)           :- memberchk(unpaved, Avoid).
avoided(Avoid, _, _, closed)            :- memberchk(closed, Avoid).
avoided(Avoid, _, broken_cistern, _)    :- memberchk(broken_cistern, Avoid).
avoided(Avoid, _, deep_pothole, _)      :- memberchk(deep_pothole, Avoid).

/* step/5: one allowed move from a place to the next, with its real cost. */
step(From, To, Km, Mins, Avoid) :-
    edge(From, To, Km, BaseMins, Type, Cond, Status),
    \+ avoided(Avoid, Type, Cond, Status),
    travel_time(BaseMins, Cond, Mins).

/* cost/4: which total Dijkstra minimises. */
cost(distance, Km, _, Km).
cost(time, _, Mins, Mins).

/* ----------------------------------------------------------
   DIJKSTRA
   find_path(+Start, +End, +Metric, +Avoid, -Path, -TotalKm, -TotalMins)
   Metric : distance | time
   Avoid  : list such as [unpaved, closed, broken_cistern, deep_pothole]
   The queue holds Cost-st(Place, ReversedPath, Km, Mins), cheapest first.
   ---------------------------------------------------------- */
find_path(Start, End, Metric, Avoid, Path, TotalKm, TotalMins) :-
    search([0-st(Start, [Start], 0, 0)], End, Metric, Avoid, [],
           Path, TotalKm, TotalMins).

/* The cheapest entry in the queue is the goal: finished. */
search([_-st(End, RevPath, Km, Mins)|_], End, _, _, _, Path, Km, Mins) :-
    !,
    reverse(RevPath, Path).

/* Already settled this place: skip it. */
search([_-st(Node, _, _, _)|Rest], End, Metric, Avoid, Visited,
       Path, TotalKm, TotalMins) :-
    memberchk(Node, Visited),
    !,
    search(Rest, End, Metric, Avoid, Visited, Path, TotalKm, TotalMins).

/* Otherwise expand it, add the new routes, sort cheapest first. */
search([_-st(Node, RevPath, Km, Mins)|Rest], End, Metric, Avoid, Visited,
       Path, TotalKm, TotalMins) :-
    findall(Cost-st(Next, [Next|RevPath], Km2, Mins2),
            ( step(Node, Next, EKm, EMins, Avoid),
              \+ memberchk(Next, Visited),
              Km2 is Km + EKm,
              Mins2 is Mins + EMins,
              cost(Metric, Km2, Mins2, Cost) ),
            NewRoutes),
    append(Rest, NewRoutes, Queue0),
    keysort(Queue0, Queue),
    search(Queue, End, Metric, Avoid, [Node|Visited], Path, TotalKm, TotalMins).

/* ----------------------------------------------------------
   OUTPUT
   ---------------------------------------------------------- */
report(Start, End, Metric, Avoid) :-
    (   find_path(Start, End, Metric, Avoid, Path, Km, Mins)
    ->  format("Path: ~w~n", [Path]),
        format("Total distance: ~w km~n", [Km]),
        format("Total time: ~w minutes~n", [Mins])
    ;   format("No path is available from ~w to ~w.~n", [Start, End])
    ).

/* ----------------------------------------------------------
   HELPERS FOR THE PYTHON GUI
   Python calls these and reads the lines they print.
   ---------------------------------------------------------- */

/* gui_places: prints every place in the network, one per line. */
gui_places :-
    setof(P, Other^A^B^C^D^E^( edge(P, Other, A, B, C, D, E) ), Places),
    forall(member(P, Places), format("~w~n", [P])).

/* gui_route: prints PATH, KM and MINS lines, or NOPATH if no route exists. */
gui_route(Start, End, Metric, Avoid) :-
    (   find_path(Start, End, Metric, Avoid, Path, Km, Mins)
    ->  atomic_list_concat(Path, ',', PathText),
        format("PATH ~w~n", [PathText]),
        format("KM ~w~n", [Km]),
        format("MINS ~w~n", [Mins])
    ;   format("NOPATH~n")
    ).

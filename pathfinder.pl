% pathfinder.pl - Path-finding rules (P2)
%
% Finds the best route between two places. It does NOT keep its own road
% data. All roads come from rules.pl (P1), which loads roads.pl.
%
% Uses connected(From, To, Km, Mins) from rules.pl. That predicate already:
%   - skips closed roads (admin, severely damaged, rainy-season roads)
%   - gives both directions for two_way roads and one for one_way roads
%   - includes the +5 minute delay in Mins
% So the +5 rule is not repeated here.
%
% Run from this folder:  swipl pathfinder.pl
%   ?- find_path('Papine', 'Constant Spring', time, [], P, Km, Mins).

:- consult(rules).

% ---------------------------------------------------------------------
% Choosing the algorithm from the criteria
% ---------------------------------------------------------------------
% Prolog picks the algorithm from the criteria the user selected.
%   distance : Dijkstra's algorithm (shortest distance)
%   time     : A* algorithm (fastest route), with a heuristic

choose_algorithm(distance, dijkstra).
choose_algorithm(time, astar).

algorithm_name(dijkstra, 'Dijkstra').
algorithm_name(astar, 'A*').

% heuristic_cost(+Algorithm, +Metric, +AvoidList, -H)
% H is the lowest cost the rest of the trip can possibly have when the
% car is not at the end yet. At least one more road must be driven, so
% H is the cost of the cheapest usable road in the whole network.
% That never overestimates, so A* still finds the best route.
% Dijkstra uses no heuristic, so its H is 0.
heuristic_cost(dijkstra, _, _, 0).
heuristic_cost(astar, Metric, AvoidList, H) :-
    findall(Cost,
            ( usable(_, _, Km, Mins, AvoidList),
              cost_of(Metric, Km, Mins, Cost) ),
            Costs),
    (   Costs == []
    ->  H = 0
    ;   min_list(Costs, H)
    ).

% ---------------------------------------------------------------------
% Avoid options
% ---------------------------------------------------------------------
% AvoidList can hold: unpaved, broken_cisterns, deep_potholes,
% falling_rocks. Closed roads are always avoided, which matches the
% "avoid closed roads" option, unless the list also holds allow_closed.
% The closed key itself is accepted and changes nothing.
%
% connected/4 does not say what a road is like, so the type and
% conditions are looked up from the road fact that the edge came from.
% Conditions are read with all_conditions/3 from rules.pl so an inferred
% deep_potholes (more than 3 inches) counts too.

% road_traits(+From, +To, -Type, -Conditions)
road_traits(F, T, Type, All) :-
    road(F, T, _, _, Type, Stored, Inches, _, _, _),
    all_conditions(Stored, Inches, All).
road_traits(F, T, Type, All) :-
    road(T, F, _, _, Type, Stored, Inches, _, two_way, _),
    all_conditions(Stored, Inches, All).

% has_trait(+Avoid, +Type, +Conditions): the road has something to avoid.
has_trait(unpaved, unpaved, _) :- !.
has_trait(Avoid, _, Conditions) :-
    Avoid \== unpaved,
    memberchk(Avoid, Conditions).

% closed_road(?From, ?To, -Km, -Mins): a road the admin has closed.
% Only used when the user chooses to allow closed roads.
closed_road(F, T, Km, Mins) :-
    road(F, T, Km, Base, _, Stored, Inches, closed, _, _),
    all_conditions(Stored, Inches, All),
    travel_time(Base, All, Mins).
closed_road(F, T, Km, Mins) :-
    road(T, F, Km, Base, _, Stored, Inches, closed, two_way, _),
    all_conditions(Stored, Inches, All),
    travel_time(Base, All, Mins).

% drivable(?From, ?To, -Km, -Mins, +AvoidList)
drivable(F, T, Km, Mins, _) :-
    connected(F, T, Km, Mins).
drivable(F, T, Km, Mins, AvoidList) :-
    memberchk(allow_closed, AvoidList),
    closed_road(F, T, Km, Mins).

% usable(?From, ?To, -Km, -Mins, +AvoidList): a road that can be driven
% and has none of the things the user wants to avoid.
usable(F, T, Km, Mins, AvoidList) :-
    drivable(F, T, Km, Mins, AvoidList),
    \+ ( road_traits(F, T, Type, Conditions),
         member(Avoid, AvoidList),
         has_trait(Avoid, Type, Conditions) ).

% ---------------------------------------------------------------------
% The search
% ---------------------------------------------------------------------
% The queue holds Cost-n(Place, ReversedPath, KmSoFar, MinsSoFar).
% It is kept sorted by Cost with keysort, so the cheapest route is always
% first. Cost is the price so far plus the heuristic H. For Dijkstra H is
% 0, so Cost is just the price so far.

cost_of(distance, Km, _, Km).
cost_of(time, _, Mins, Mins).

% find_path(+Start, +End, +Metric, +AvoidList, -Path, -Km, -Mins)
find_path(Start, End, Metric, AvoidList, Path, Km, Mins) :-
    choose_algorithm(Metric, Algorithm),
    heuristic_cost(Algorithm, Metric, AvoidList, H),
    search([0-n(Start, [Start], 0, 0)], End, Metric, AvoidList, H, [],
           Path, Km, Mins), !.

% 1. The cheapest place in the queue is the end: done.
search([_-n(End, RevPath, K, M)|_], End, _, _, _, _, Path, K, M) :-
    !,
    reverse(RevPath, Path).
% 2. Already settled this place by a cheaper route: skip it.
search([_-n(Place, _, _, _)|Rest], End, Metric, AvoidList, H, Settled,
       Path, K, M) :-
    memberchk(Place, Settled),
    !,
    search(Rest, End, Metric, AvoidList, H, Settled, Path, K, M).
% 3. Settle it, add every usable neighbour, sort, carry on.
search([_-n(Place, RevPath, K0, M0)|Rest], End, Metric, AvoidList, H,
       Settled, Path, K, M) :-
    findall(Cost-n(Next, [Next|RevPath], K1, M1),
            ( usable(Place, Next, Dk, Dm, AvoidList),
              \+ memberchk(Next, Settled),
              K1 is K0 + Dk,
              M1 is M0 + Dm,
              cost_of(Metric, K1, M1, Price),
              estimate(Next, End, H, Price, Cost) ),
            Neighbours),
    append(Rest, Neighbours, Queue0),
    keysort(Queue0, Queue),
    search(Queue, End, Metric, AvoidList, H, [Place|Settled], Path, K, M).

% estimate(+Place, +End, +H, +Price, -Cost): at the end nothing is left to
% drive, so the heuristic is not added.
estimate(End, End, _, Price, Price) :- !.
estimate(_, _, H, Price, Cost) :-
    Cost is Price + H.

% ---------------------------------------------------------------------
% Output for the Python GUI (one tab-separated line per item)
% ---------------------------------------------------------------------

% gui_places: every place that appears in the road facts, sorted.
gui_places :-
    setof(P, place(P), Places),
    forall(member(P, Places), format("~w~n", [P])).

place(P) :- road(P, _, _, _, _, _, _, _, _, _).
place(P) :- road(_, P, _, _, _, _, _, _, _, _).

% gui_algorithm(+Metric): prints the name of the algorithm Prolog chose.
gui_algorithm(Metric) :-
    choose_algorithm(Metric, Algorithm),
    algorithm_name(Algorithm, Name),
    format("~w~n", [Name]).

% gui_route(+Start, +End, +Metric, +AvoidList)
gui_route(Start, End, Metric, AvoidList) :-
    (   find_path(Start, End, Metric, AvoidList, Path, Km, Mins)
    ->  atomic_list_concat(Path, '\t', Line),
        format("PATH\t~w~n", [Line]),
        format("KM\t~w~n", [Km]),
        format("MINS\t~w~n", [Mins])
    ;   format("NOPATH~n")
    ).

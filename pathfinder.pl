% pathfinder.pl - Path-finding rules (P2)
%
% Finds the best route between two places. It does NOT keep its own road
% data. All roads come from rules.pl (P1), which loads roads.pl.
%
% Uses connected(From, To, Km, Mins) from rules.pl. That predicate already:
%   - skips closed roads (admin, severely damaged, rainy-season roads)
%   - gives both directions for two_way roads and one for one_way roads
%   - includes the +5 minute delay in Mins
% So no +5 or closed-road logic is repeated here.
%
% Run from this folder:  swipl pathfinder.pl
%   ?- find_path('Papine', 'Constant Spring', time, [], P, Km, Mins).

:- consult(rules).

% ---------------------------------------------------------------------
% Avoid options (unpaved, broken_cisterns, deep_potholes, falling_rocks)
% ---------------------------------------------------------------------
% connected/4 does not say what a road is like, so the type and conditions
% are looked up from the road fact that the edge came from. Conditions are
% read with all_conditions/3 from rules.pl so an inferred deep_potholes
% (more than 3 inches) counts too.

% shortcut: assumes one road fact per place pair (roads.py refuses a second
% one), so the traits are looked up by pair, not by edge. Upgrade to passing
% the edge itself if duplicate or reverse facts for a pair ever become legal.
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

% usable(+From, +To, -Km, -Mins, +AvoidList): a drivable edge that has none
% of the things the user wants to avoid.
usable(F, T, Km, Mins, AvoidList) :-
    connected(F, T, Km, Mins),
    \+ ( road_traits(F, T, Type, Conditions),
         member(Avoid, AvoidList),
         has_trait(Avoid, Type, Conditions) ).

% ---------------------------------------------------------------------
% Dijkstra's algorithm
% ---------------------------------------------------------------------
% The queue holds Cost-n(Place, ReversedPath, KmSoFar, MinsSoFar).
% It is kept sorted by Cost with keysort, so the cheapest route is always
% first. Metric is distance (cost = km) or time (cost = minutes).

cost_of(distance, Km, _, Km).
cost_of(time, _, Mins, Mins).

% find_path(+Start, +End, +Metric, +AvoidList, -Path, -Km, -Mins)
find_path(Start, End, Metric, AvoidList, Path, Km, Mins) :-
    search([0-n(Start, [Start], 0, 0)], End, Metric, AvoidList, [],
           Path, Km, Mins), !.

% 1. The cheapest place in the queue is the end: done.
search([_-n(End, RevPath, K, M)|_], End, _, _, _, Path, K, M) :-
    !,
    reverse(RevPath, Path).
% 2. Already settled this place by a cheaper route: skip it.
search([_-n(Place, _, _, _)|Rest], End, Metric, AvoidList, Settled,
       Path, K, M) :-
    memberchk(Place, Settled),
    !,
    search(Rest, End, Metric, AvoidList, Settled, Path, K, M).
% 3. Settle it, add every usable neighbour, sort, carry on.
search([_-n(Place, RevPath, K0, M0)|Rest], End, Metric, AvoidList, Settled,
       Path, K, M) :-
    findall(Cost-n(Next, [Next|RevPath], K1, M1),
            ( usable(Place, Next, Dk, Dm, AvoidList),
              \+ memberchk(Next, Settled),
              K1 is K0 + Dk,
              M1 is M0 + Dm,
              cost_of(Metric, K1, M1, Cost) ),
            Neighbours),
    append(Rest, Neighbours, Queue0),
    keysort(Queue0, Queue),
    search(Queue, End, Metric, AvoidList, [Place|Settled], Path, K, M).

% ---------------------------------------------------------------------
% Output for the Python GUI (one tab-separated line per item)
% ---------------------------------------------------------------------

% gui_places: every place that appears in the road facts, sorted.
% findall+sort, not setof: an empty network must print nothing and succeed.
gui_places :-
    findall(P, place(P), Found),
    sort(Found, Places),
    forall(member(P, Places), format("~w~n", [P])).

place(P) :- road(P, _, _, _, _, _, _, _, _, _).
place(P) :- road(_, P, _, _, _, _, _, _, _, _).

% gui_route(+Start, +End, +Metric, +AvoidList)
gui_route(Start, End, Metric, AvoidList) :-
    (   find_path(Start, End, Metric, AvoidList, Path, Km, Mins)
    ->  atomic_list_concat(Path, '\t', Line),
        format("PATH\t~w~n", [Line]),
        format("KM\t~w~n", [Km]),
        format("MINS\t~w~n", [Mins])
    ;   format("NOPATH~n")
    ).

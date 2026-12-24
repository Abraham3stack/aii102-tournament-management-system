"""Ranking checks; run with PYTHONPATH=. python3 -B tests/test_rankings.py."""

import random
from copy import deepcopy

import fixtures
import groups
import knockout
import main
import rankings
import results
import scheduling
import tournament_formats


def expect_value_error(function, *args):
    try:
        function(*args)
    except ValueError:
        return
    raise AssertionError("Expected ValueError.")


def played(ids, scores):
    matches = fixtures.generate_round_robin_fixtures(ids, 1)["matches"]
    return matches, {
        match["match_id"]: results.create_result(match, *score, number)
        for number, (match, score) in enumerate(zip(matches, scores), 1)
    }


def test_standings_scores_points_and_zero_matches():
    matches, outcomes = played(["A", "B", "C"], [(3, 1), (1, 1), (2, 0)])
    saved = deepcopy((matches, outcomes))
    rows = rankings.calculate_standings(["C", "B", "D", "A"], matches, outcomes)
    assert rows == [
        {"participant_id": "A", "played": 2, "wins": 1, "draws": 1, "losses": 0,
         "scores_for": 4, "scores_against": 2, "score_difference": 2, "points": 4, "rank": 1},
        {"participant_id": "B", "played": 2, "wins": 1, "draws": 0, "losses": 1,
         "scores_for": 3, "scores_against": 3, "score_difference": 0, "points": 3, "rank": 2},
        {"participant_id": "C", "played": 2, "wins": 0, "draws": 1, "losses": 1,
         "scores_for": 1, "scores_against": 3, "score_difference": -2, "points": 1, "rank": 3},
        {"participant_id": "D", "played": 0, "wins": 0, "draws": 0, "losses": 0,
         "scores_for": 0, "scores_against": 0, "score_difference": 0, "points": 0, "rank": 4},
    ]
    assert (matches, outcomes) == saved
    assert rankings.select_top_two(rows) == ["A", "B"]
    assert rankings.calculate_standings([], [], {}) == []


def test_all_ranking_tie_breaks():
    match_a = {"match_id": "M1", "participant_ids": ["A", "B"]}
    match_c = {"match_id": "M2", "participant_ids": ["C", "D"]}
    for first_score, second_score, expected in [
        ((1, 0), (2, 0), ["C", "A"]),
        ((2, 1), (3, 2), ["C", "A"]),
        ((2, 1), (2, 1), ["A", "C"]),
        ((1, 0), (10, 10), ["A", "C"]),
    ]:
        outcomes = {
            "M1": results.create_result(match_a, *first_score, 1),
            "M2": results.create_result(match_c, *second_score, 2),
        }
        rows = rankings.calculate_standings(
            ["D", "C", "B", "A"], [match_a, match_c], outcomes
        )
        assert [row["participant_id"] for row in rows[:2]] == expected


def test_invalid_and_incomplete_results():
    matches, outcomes = played(["A", "B"], [(1, 0)])
    bad_results = []
    for changes in [
        {"match_id": "wrong"}, {"result_id": ""}, {"scores": {"A": 1}},
        {"scores": {"A": 1, "B": -1}}, {"scores": {"A": True, "B": 0}},
        {"winner_id": "B"}, {"tie_break_method": "manual_selection"},
    ]:
        invalid = deepcopy(outcomes)
        invalid["M001"].update(changes)
        bad_results.append(invalid)
    bad_results.extend([{}, dict(outcomes, unknown=outcomes["M001"])])
    for invalid in bad_results:
        expect_value_error(rankings.calculate_standings, ["A", "B"], matches, invalid)
    for ids, match_list in [
        (["A", "A"], matches), (["A"], matches),
        (["A", "B"], matches + matches), (["A", ""], matches),
    ]:
        expect_value_error(rankings.calculate_standings, ids, match_list, outcomes)
    matches, outcomes = played(["A", "B", "C"], [(1, 0), (1, 1), (2, 0)])
    repeated = deepcopy(outcomes)
    repeated["M002"]["result_id"] = repeated["M001"]["result_id"]
    expect_value_error(rankings.calculate_standings, ["A", "B", "C"], matches, repeated)
    resolved_group_draw = deepcopy(outcomes)
    resolved_group_draw["M002"].update(winner_id="A", tie_break_method="manual_selection")
    expect_value_error(
        rankings.calculate_standings, ["A", "B", "C"], matches, resolved_group_draw
    )
    for rows in ([], [{"participant_id": "A"}],
                 [{"participant_id": "A"}, {"participant_id": "A"}]):
        expect_value_error(rankings.select_top_two, rows)


def test_champion_requires_completed_league_or_final():
    matches, outcomes = played(["A", "B", "C"], [(2, 0), (1, 1), (1, 0)])
    partial = dict(outcomes)
    del partial["M003"]
    rows = rankings.calculate_standings(
        ["A", "B", "C"], matches[:2], partial
    )
    assert rankings.determine_champion("league", rows, None, matches, partial) is None
    rows = rankings.calculate_standings(["A", "B", "C"], matches, outcomes)
    assert rankings.determine_champion("league", rows, None, matches, outcomes) == "A"
    expect_value_error(rankings.determine_champion, "league", list(reversed(rows)), None, matches, outcomes)
    invalid_rows = deepcopy(rows)
    invalid_rows[0]["rank"] = 2
    expect_value_error(rankings.determine_champion, "league", invalid_rows, None, matches, outcomes)
    malformed = deepcopy(matches)
    malformed[-1]["participant_ids"] = ["A", None]
    expect_value_error(rankings.determine_champion, "league", rows, None, malformed, outcomes)
    expect_value_error(rankings.determine_champion, "unknown", rows, None, matches, outcomes)

    created = knockout.create_bracket([
        {"participant_id": "A", "group_id": None},
        {"participant_id": "B", "group_id": None},
    ], "knockout", 1)
    final = created["ready_matches"][0]
    assert rankings.determine_champion("knockout", [], created["bracket"], [final], {}) is None
    drawn = results.create_result(final, 1, 1, 1)
    resolved = knockout.resolve_manual_draw(drawn, "B")
    final_results = {final["match_id"]: resolved}
    advanced = knockout.advance_bracket(created["bracket"], final_results, 2)
    assert rankings.determine_champion(
        "knockout", [], advanced["bracket"], [final], final_results
    ) == "B"
    incorrect = deepcopy(advanced["bracket"])
    incorrect["champion_id"] = "A"
    expect_value_error(rankings.determine_champion, "knockout", [], incorrect, [final], final_results)
    expect_value_error(
        rankings.determine_champion, "knockout", [],
        {"format": "knockout", "champion_id": None}, [], {},
    )

    three = knockout.create_bracket([
        {"participant_id": item, "group_id": None} for item in ("A", "B", "C")
    ], "knockout", 1)
    first_match = three["ready_matches"][0]
    first_result = results.create_result(first_match, 1, 0, 1)
    premature = deepcopy(three["bracket"])
    premature["champion_id"] = first_result["winner_id"]
    expect_value_error(
        rankings.determine_champion, "knockout", [], premature, [first_match],
        {first_match["match_id"]: first_result},
    )

    four = knockout.create_bracket([
        {"participant_id": item, "group_id": None} for item in ("A", "B", "C", "D")
    ], "knockout", 1)
    first_round = four["ready_matches"]
    first_results = {
        match["match_id"]: results.create_result(match, 1, 0, number)
        for number, match in enumerate(first_round, 1)
    }
    semifinals = knockout.advance_bracket(four["bracket"], first_results, 3)
    final_match = semifinals["ready_matches"][0]
    final_result = results.create_result(final_match, 1, 0, 3)
    complete_results = dict(first_results, **{final_match["match_id"]: final_result})
    complete = knockout.advance_bracket(semifinals["bracket"], complete_results, 4)
    del complete_results[first_round[0]["match_id"]]
    assert rankings.determine_champion(
        "knockout", [], complete["bracket"], first_round + [final_match], complete_results
    ) is None


def test_real_group_to_knockout_scheduling_and_results():
    entrants = [{"participant_id": f"P{i}", "name": f"Team {i}"} for i in range(1, 9)]
    config = {
        "format": "group_to_knockout", "group_count": 2, "random_seed": 13,
        "result_mode": "random", "horizon_slots": 40, "slot_duration_minutes": 60,
        "match_duration_minutes": 60, "minimum_rest_minutes": 60,
    }
    venues = [
        {"venue_id": f"V{i}", "name": f"Court {i}", "available_slots": list(range(40))}
        for i in (1, 2)
    ]
    allocation = groups.allocate_groups(entrants, 2, 13)
    tournament = tournament_formats.build_tournament(entrants, config, allocation)
    matches = list(tournament["matches"])
    schedule = {"assignments": [], "unscheduled_match_ids": [], "deferred_match_ids": []}
    outcomes = {}
    rng = random.Random(13)
    schedule = scheduling.schedule_matches(matches, venues, config, [], schedule)
    number = main._collect_results(matches, schedule, config, rng, outcomes, 1)
    standings = main._group_standings(allocation, matches, outcomes)
    prepared = tournament_formats.prepare_group_knockout_stage(
        standings, list(outcomes), tournament["next_match_number"]
    )
    bracket = prepared["bracket"]
    current = prepared["ready_matches"]
    next_match = prepared["next_match_number"]
    while current:
        matches.extend(current)
        schedule = scheduling.schedule_matches(matches, venues, config, list(outcomes), schedule)
        number = main._collect_results(current, schedule, config, rng, outcomes, number)
        advanced = knockout.advance_bracket(bracket, outcomes, next_match)
        bracket = advanced["bracket"]
        current = advanced["ready_matches"]
        next_match = advanced["next_match_number"]
    assert len(matches) == len(outcomes) == len(schedule["assignments"]) == 15
    assert not schedule["unscheduled_match_ids"] and not schedule["deferred_match_ids"]
    assert rankings.determine_champion(
        "group_to_knockout", [], bracket, matches, outcomes
    ) == bracket["champion_id"]


if __name__ == "__main__":
    tests = [
        test_standings_scores_points_and_zero_matches,
        test_all_ranking_tie_breaks,
        test_invalid_and_incomplete_results,
        test_champion_requires_completed_league_or_final,
        test_real_group_to_knockout_scheduling_and_results,
    ]
    for test in tests:
        test()
    print(f"{len(tests)} ranking checks passed.")

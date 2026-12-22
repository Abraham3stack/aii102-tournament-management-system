"""Fixture checks; run with PYTHONPATH=. python3 -B tests/test_fixtures.py."""

from copy import deepcopy
from unittest.mock import patch

import fixtures
import groups
import knockout
import scheduling
import tournament_formats


def expect_value_error(*args):
    try:
        fixtures.generate_round_robin_fixtures(*args)
    except ValueError:
        return
    raise AssertionError("Expected ValueError.")


def test_pairings_in_input_order_and_match_schema():
    ids = ["A", "B", "C", "D"]
    original = list(ids)
    generated = fixtures.generate_round_robin_fixtures(ids, 998, "G001")
    assert ids == original
    matches = generated["matches"]
    assert [match["participant_ids"] for match in matches] == [
        ["A", "B"], ["A", "C"], ["A", "D"],
        ["B", "C"], ["B", "D"], ["C", "D"],
    ]
    assert [match["match_id"] for match in matches] == [
        "M998", "M999", "M1000", "M1001", "M1002", "M1003"
    ]
    assert generated["next_match_number"] == 1004
    assert matches[0] == {
        "match_id": "M998", "participant_ids": ["A", "B"], "stage": "group",
        "group_id": "G001", "round_number": None, "depends_on": [],
        "same_group_rematch": False,
    }
    matches[0]["depends_on"].append("M000")
    assert matches[1]["depends_on"] == []


def test_odd_group_pairings_without_bye_matches():
    ids = ["A", "B", "C", "D", "E"]
    generated = fixtures.generate_round_robin_fixtures(ids, 1)
    matches = generated["matches"]
    assert len(matches) == 10 and generated["next_match_number"] == 11
    assert all(match["stage"] == "league" and match["group_id"] is None for match in matches)
    assert all(len(match["participant_ids"]) == 2 and None not in match["participant_ids"]
               for match in matches)
    assert len({tuple(match["participant_ids"]) for match in matches}) == 10
    assert all(sum(item in match["participant_ids"] for match in matches) == 4 for item in ids)
    for entrants in ([], ["A"]):
        assert fixtures.generate_round_robin_fixtures(entrants, 7) == {
            "matches": [], "next_match_number": 7,
        }


def test_reject_invalid_fixture_inputs():
    for ids, number, group_id in [
        (None, 1, None), ("AB", 1, None), (["A", "A"], 1, None),
        (["A", None], 1, None), (["A", " "], 1, None),
        (["A", "B"], 0, None), (["A", "B"], True, None),
        (["A", "B"], 1, ""), (["A", "B"], 1, 1),
    ]:
        expect_value_error(ids, number, group_id)


def test_uneven_allocated_groups_generate_all_pairings():
    entrants = [
        {"participant_id": f"P{number}", "name": f"Team {number}"}
        for number in range(9)
    ]
    allocated = groups.allocate_groups(entrants, 2, 4)
    groups.validate_group_to_knockout(allocated)
    assert [len(group["participant_ids"]) for group in allocated] == [5, 4]
    next_number = 1
    for group in allocated:
        ids = group["participant_ids"]
        generated = fixtures.generate_round_robin_fixtures(ids, next_number, group["group_id"])
        expected_pairs = {
            (ids[index], other)
            for index in range(len(ids))
            for other in ids[index + 1:]
        }
        assert {tuple(match["participant_ids"]) for match in generated["matches"]} == expected_pairs
        assert len(generated["matches"]) == len(expected_pairs)
        next_number = generated["next_match_number"]
    assert next_number == 17


def test_group_fixtures_through_knockout_scheduling():
    participants = [
        {"participant_id": f"P{number}", "name": f"Team {number}"}
        for number in range(1, 9)
    ]
    config = {
        "format": "group_to_knockout", "group_count": 2, "random_seed": 13,
        "result_mode": "random", "horizon_slots": 40,
        "slot_duration_minutes": 60, "match_duration_minutes": 60,
        "minimum_rest_minutes": 60,
    }
    venues = [
        {"venue_id": "V001", "name": "Court 1", "available_slots": list(range(40))},
        {"venue_id": "V002", "name": "Court 2", "available_slots": list(range(40))},
    ]
    allocated = groups.allocate_groups(participants, 2, 13)
    saved = deepcopy((participants, allocated, config, venues))
    tournament = tournament_formats.build_tournament(participants, config, allocated)
    matches = tournament["matches"]
    assert len(matches) == 12 and tournament["next_match_number"] == 13
    assert [match["group_id"] for match in matches] == ["G001"] * 6 + ["G002"] * 6
    empty_schedule = {"assignments": [], "unscheduled_match_ids": [], "deferred_match_ids": []}
    schedule = scheduling.schedule_matches(matches, venues, config, [], empty_schedule)
    assert len(schedule["assignments"]) == 12
    assert not schedule["unscheduled_match_ids"] and not schedule["deferred_match_ids"]

    completed = [match["match_id"] for match in matches]
    group_standings = [
        {
            "group_id": group["group_id"],
            "standings": [
                {"participant_id": participant_id, "played": 3}
                for participant_id in group["participant_ids"]
            ],
        }
        for group in allocated
    ]
    with patch("rankings.select_top_two", side_effect=lambda rows: [
        rows[0]["participant_id"], rows[1]["participant_id"]
    ]):
        prepared = tournament_formats.prepare_group_knockout_stage(
            group_standings, completed, tournament["next_match_number"]
        )
    semifinals = prepared["ready_matches"]
    previous_assignments = deepcopy(schedule["assignments"])
    schedule = scheduling.schedule_matches(matches + semifinals, venues, config, completed, schedule)
    assert schedule["assignments"][:12] == previous_assignments
    assert len(schedule["assignments"]) == 14 and not schedule["unscheduled_match_ids"]
    results = {}
    for match in semifinals:
        first, second = match["participant_ids"]
        results[match["match_id"]] = {
            "match_id": match["match_id"], "scores": {first: 1, second: 0},
            "winner_id": first, "tie_break_method": None,
        }
    advanced = knockout.advance_bracket(
        prepared["bracket"], results, prepared["next_match_number"]
    )
    final = advanced["ready_matches"]
    previous_assignments = deepcopy(schedule["assignments"])
    schedule = scheduling.schedule_matches(
        matches + semifinals + final, venues, config,
        completed + list(results), schedule,
    )
    assert len(final) == 1 and final[0]["match_id"] == "M015"
    assert schedule["assignments"][:14] == previous_assignments
    assert len(schedule["assignments"]) == 15
    assert not schedule["unscheduled_match_ids"] and not schedule["deferred_match_ids"]
    assert (participants, allocated, config, venues) == saved


if __name__ == "__main__":
    tests = [
        test_pairings_in_input_order_and_match_schema,
        test_odd_group_pairings_without_bye_matches,
        test_reject_invalid_fixture_inputs,
        test_uneven_allocated_groups_generate_all_pairings,
        test_group_fixtures_through_knockout_scheduling,
    ]
    for test in tests:
        test()
    print(f"{len(tests)} fixture checks passed.")

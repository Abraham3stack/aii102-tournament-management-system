"""Experiment checks; run with PYTHONPATH=. python3 -B tests/test_experiments.py."""

import random
from contextlib import ExitStack
from copy import deepcopy
from unittest.mock import patch

import experiments
import tournament_formats


def participant_sets():
    return {
        count: [
            {"participant_id": f"P{number:03d}", "name": f"Team {number}"}
            for number in range(1, count + 1)
        ]
        for count in (8, 16, 32)
    }


def venues(horizon):
    return [
        {"venue_id": "V001", "name": "Court 1", "available_slots": list(range(horizon))},
        {"venue_id": "V002", "name": "Court 2", "available_slots": list(range(horizon))},
    ]


def config(horizon):
    return {
        "random_seed": 13, "result_mode": "random", "horizon_slots": horizon,
        "minimum_rest_minutes": 60,
    }


def allocate_groups(records, group_count, seed):
    assert group_count == 2
    shuffled = list(records)
    random.Random(seed).shuffle(shuffled)
    return [
        {
            "group_id": f"G{index + 1:03d}",
            "participant_ids": [item["participant_id"] for item in shuffled[index::2]],
        }
        for index in range(2)
    ]


def fixture_records(ids, first_number, group_id=None):
    matches = []
    number = first_number
    for index, first in enumerate(ids):
        for second in ids[index + 1:]:
            matches.append({
                "match_id": f"M{number:03d}", "participant_ids": [first, second],
                "stage": "group" if group_id else "league", "group_id": group_id,
                "round_number": None, "depends_on": [], "same_group_rematch": False,
            })
            number += 1
    return {"matches": matches, "next_match_number": number}


def random_results(matches, settings, rng, first_number):
    generated = {}
    for number, match in enumerate(matches, first_number):
        first, second = match["participant_ids"]
        score_a = rng.randint(settings["random_score_min"], settings["random_score_max"])
        score_b = rng.randint(settings["random_score_min"], settings["random_score_max"])
        winner = first if score_a > score_b else second if score_b > score_a else None
        generated[match["match_id"]] = {
            "result_id": f"R{number:03d}", "match_id": match["match_id"],
            "scores": {first: score_a, second: score_b},
            "winner_id": winner, "tie_break_method": None,
        }
    return generated


def standings(ids, matches, outcomes):
    assert set(outcomes) == {match["match_id"] for match in matches}
    return [
        {
            "participant_id": participant_id,
            "played": sum(participant_id in match["participant_ids"] for match in matches),
        }
        for participant_id in ids
    ]


def mock_unfinished_modules(stack):
    patches = {
        "participants.validate_participants": {},
        "groups.allocate_groups": {"side_effect": allocate_groups},
        "groups.validate_group_to_knockout": {},
        "fixtures.generate_round_robin_fixtures": {"side_effect": fixture_records},
        "results.generate_random_results": {"side_effect": random_results},
        "rankings.calculate_standings": {"side_effect": standings},
        "rankings.select_top_two": {
            "side_effect": lambda rows: [row["participant_id"] for row in rows[:2]]
        },
    }
    return {
        name: stack.enter_context(patch(name, **options))
        for name, options in patches.items()
    }


def expect_value_error(sets, venue_records, settings):
    try:
        experiments.compare_formats(sets, venue_records, settings)
    except ValueError:
        return
    raise AssertionError("Expected ValueError.")


def test_all_sizes_and_formats():
    sets = participant_sets()
    venue_records = venues(1000)
    settings = config(1000)
    originals = deepcopy((sets, venue_records, settings))
    with ExitStack() as stack:
        mocks = mock_unfinished_modules(stack)
        initial_states = {}

        def capture_random_results(matches, settings, rng, first_number):
            key = (settings["format"], len(sets_for_call[0]))
            if first_number == 1:
                initial_states.setdefault(key, []).append(rng.getstate())
            return random_results(matches, settings, rng, first_number)

        sets_for_call = [None]
        original_build = experiments.tournament_formats.build_tournament

        def capture_build(records, settings, allocated_groups):
            sets_for_call[0] = records
            return original_build(records, settings, allocated_groups)

        mocks["results.generate_random_results"].side_effect = capture_random_results
        stack.enter_context(patch(
            "tournament_formats.build_tournament", side_effect=capture_build
        ))
        records = experiments.compare_formats(sets, venue_records, settings)
        repeated = experiments.compare_formats(sets, venue_records, settings)

    assert records == repeated
    expected_state = random.Random(settings["random_seed"]).getstate()
    assert len(initial_states) == 9
    assert all(states == [expected_state, expected_state] for states in initial_states.values())
    assert (sets, venue_records, settings) == originals
    assert [(item["participant_count"], item["format"]) for item in records] == [
        (count, name)
        for count in (8, 16, 32)
        for name in ("league", "knockout", "group_to_knockout")
    ]
    for item in records:
        count = item["participant_count"]
        name = item["format"]
        expected = {
            "league": count * (count - 1) // 2,
            "knockout": count - 1,
            "group_to_knockout": 2 * (count // 2) * (count // 2 - 1) // 2 + 3,
        }[name]
        assert set(item) == {
            "participant_count", "format", "participants", "venues", "config",
            "schedule", "metrics", "status",
        }
        assert item["status"] == "complete"
        assert item["participants"] == sets[count] and item["venues"] == venue_records
        assert item["config"]["random_seed"] == 13 and item["config"]["group_count"] == 2
        assert item["config"]["minimum_rest_minutes"] == 60
        assert item["schedule"]["unscheduled_match_ids"] == []
        assert item["schedule"]["deferred_match_ids"] == []
        assert item["metrics"]["generated_match_count"] == expected
        assert item["metrics"]["scheduled_match_count"] == expected
        assert item["metrics"]["completed_match_count"] == expected
        assert item["metrics"]["unscheduled_match_count"] == 0
        assert item["metrics"]["minimum_rest_minutes"] >= 60
    records[0]["participants"][0]["name"] = "Changed"
    records[0]["venues"][0]["available_slots"].clear()
    assert records[1]["participants"] == sets[8]
    assert records[1]["venues"] == venue_records


def test_partial_schedules_and_reproducibility():
    sets = participant_sets()
    venue_records = venues(1)
    settings = config(1)
    with ExitStack() as stack:
        mocks = mock_unfinished_modules(stack)
        first = experiments.compare_formats(sets, venue_records, settings)
        second = experiments.compare_formats(sets, venue_records, settings)
        assert first == second
        assert all(item["status"] == "partial" for item in first)
        for item in first:
            assert item["schedule"]["unscheduled_match_ids"]
            values = item["metrics"]
            assert values["completed_match_count"] == values["scheduled_match_count"]
            assert values["unscheduled_match_count"] > 0
        assert not mocks["rankings.calculate_standings"].called


def test_partial_record_retains_deferred_matches():
    saved_schedules = []
    real_schedule = experiments.scheduling.schedule_matches

    def fixtures_with_deferred_match(ids, first_number, group_id=None):
        generated = fixture_records(ids, first_number, group_id)
        if len(ids) == 8 and group_id is None:
            generated["matches"][0]["depends_on"] = ["M999"]
        return generated

    def capture_schedule(matches, venue_records, settings, completed, existing):
        scheduled = real_schedule(matches, venue_records, settings, completed, existing)
        if settings["format"] == "league" and len(matches) == 28:
            saved_schedules.append(deepcopy(scheduled))
        return scheduled

    with ExitStack() as stack:
        mocks = mock_unfinished_modules(stack)
        mocks["fixtures.generate_round_robin_fixtures"].side_effect = fixtures_with_deferred_match
        stack.enter_context(patch(
            "scheduling.schedule_matches", side_effect=capture_schedule
        ))
        records = experiments.compare_formats(participant_sets(), venues(1), config(1))
        scored_matches = mocks["results.generate_random_results"].call_args_list[0].args[0]

    record = records[0]
    assert record["participant_count"] == 8 and record["format"] == "league"
    assert record["status"] == "partial"
    assert len(saved_schedules) == 1
    assert record["schedule"] == saved_schedules[0]
    assert record["schedule"]["assignments"]
    assert record["schedule"]["unscheduled_match_ids"]
    assert record["schedule"]["deferred_match_ids"] == ["M001"]
    assert all(match["match_id"] != "M001" for match in scored_matches)
    assert record["metrics"]["unscheduled_match_count"] == (
        len(record["schedule"]["unscheduled_match_ids"]) + 1
    )


def test_knockout_stops_when_a_later_round_cannot_be_scheduled():
    with ExitStack() as stack:
        mock_unfinished_modules(stack)
        records = experiments.compare_formats(participant_sets(), venues(3), config(3))
    record = next(
        item for item in records
        if item["participant_count"] == 8 and item["format"] == "knockout"
    )
    assert record["status"] == "partial"
    assert record["metrics"]["generated_match_count"] == 6
    assert record["metrics"]["scheduled_match_count"] == 5
    assert record["metrics"]["completed_match_count"] == 5
    assert record["schedule"]["unscheduled_match_ids"] == ["M006"]


def test_invalid_inputs_and_real_dependencies():
    sets = participant_sets()
    venue_records = venues(3)
    settings = config(3)
    missing = dict(sets)
    del missing[16]
    expect_value_error(missing, venue_records, settings)
    extra = dict(sets, **{"other": []})
    expect_value_error(extra, venue_records, settings)
    wrong_length = dict(sets)
    wrong_length[8] = sets[8][:-1]
    expect_value_error(wrong_length, venue_records, settings)
    expect_value_error(sets, venue_records, dict(settings, result_mode="manual"))
    with ExitStack() as stack:
        mock_unfinished_modules(stack)
        duplicate = deepcopy(sets)
        duplicate[16][1]["participant_id"] = duplicate[16][0]["participant_id"]
        expect_value_error(duplicate, venue_records, settings)
        expect_value_error(sets, venue_records, dict(settings, minimum_rest_minutes=-1))
    comparisons = experiments.compare_formats(sets, venue_records, settings)
    assert len(comparisons) == 9
    assert all(record["status"] == "partial" for record in comparisons)
    assert comparisons == experiments.compare_formats(sets, venue_records, settings)


def test_real_complete_comparisons_for_eight_participants():
    entrants = participant_sets()[8]
    venue_records = venues(100)
    for format_name, match_count in [
        ("league", 28), ("knockout", 7), ("group_to_knockout", 15),
    ]:
        settings = tournament_formats.validate_tournament_config(
            dict(config(100), format=format_name, group_count=2),
            entrants, venue_records,
        )
        comparison = experiments._run_format(entrants, venue_records, settings)
        assert comparison["status"] == "complete"
        assert comparison["metrics"]["completed_match_count"] == match_count
        assert comparison == experiments._run_format(entrants, venue_records, settings)


if __name__ == "__main__":
    tests = [
        test_all_sizes_and_formats,
        test_partial_schedules_and_reproducibility,
        test_partial_record_retains_deferred_matches,
        test_knockout_stops_when_a_later_round_cannot_be_scheduled,
        test_invalid_inputs_and_real_dependencies,
        test_real_complete_comparisons_for_eight_participants,
    ]
    for test in tests:
        test()
    print(f"{len(tests)} experiment checks passed.")

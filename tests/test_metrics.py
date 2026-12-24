"""Metrics checks; run with PYTHONPATH=. python3 -B tests/test_metrics.py."""

from copy import deepcopy

import metrics
import scheduling


def participant(participant_id):
    return {"participant_id": participant_id, "name": participant_id}


def match(match_id, first, second):
    return {
        "match_id": match_id, "participant_ids": [first, second],
        "depends_on": [],
    }


def result(match):
    first, second = match["participant_ids"]
    return {
        "result_id": "R" + match["match_id"][1:], "match_id": match["match_id"],
        "scores": {first: 2, second: 1}, "winner_id": first, "tie_break_method": None,
    }


def config(horizon=6, duration=60):
    return {
        "horizon_slots": horizon, "slot_duration_minutes": 60,
        "match_duration_minutes": duration, "minimum_rest_minutes": 0,
    }


def empty_schedule():
    return {"assignments": [], "unscheduled_match_ids": [], "deferred_match_ids": []}


def expect_value_error(*args):
    try:
        metrics.calculate_metrics(*args)
    except ValueError:
        return
    raise AssertionError("Expected ValueError")


def test_metrics_from_partial_tournament():
    people = [participant(item) for item in ["A", "B", "C", "D", "E"]]
    matches = [
        match("M001", "A", "B"), match("M002", "A", "C"),
        match("M003", "B", "C"), match("M004", "D", "E"),
        match("M005", "A", None),
    ]
    schedule = {
        "assignments": [
            {"match_id": "M003", "venue_id": "V001", "slot": 4},
            {"match_id": "M001", "venue_id": "V001", "slot": 0},
            {"match_id": "M002", "venue_id": "V002", "slot": 2},
            {"match_id": "M004", "venue_id": "V001", "slot": 5},
        ],
        "unscheduled_match_ids": [],
        "deferred_match_ids": ["M005"],
    }
    venues = [
        {"venue_id": "V001", "available_slots": [0, 1, 2, 3, 4, 5]},
        {"venue_id": "V002", "available_slots": [0, 1, 2, 3, 4, 5]},
    ]
    outcomes = {item["match_id"]: result(item) for item in matches[:3]}
    inputs = deepcopy((people, matches, outcomes, schedule, venues))
    actual = metrics.calculate_metrics(people, matches, outcomes, schedule, venues, config())
    assert (people, matches, outcomes, schedule, venues) == inputs
    assert actual == {
        "generated_match_count": 5,
        "scheduled_match_count": 4,
        "unscheduled_match_count": 1,
        "completed_match_count": 3,
        "tournament_duration_minutes": 360,
        "mean_rest_minutes": 100.0,
        "minimum_rest_minutes": 60,
        "excluded_participant_ids": ["D", "E"],
        "venue_utilization_percent": 240 / 720 * 100,
        "matches_played_per_participant": {"A": 2, "B": 2, "C": 2, "D": 0, "E": 0},
    }


def test_empty_schedule_and_no_available_venues():
    people = [participant("A"), participant("B")]
    actual = metrics.calculate_metrics(
        people, [], {}, empty_schedule(), [{"venue_id": "V001", "available_slots": []}], config()
    )
    assert actual["tournament_duration_minutes"] == 0
    assert actual["mean_rest_minutes"] is None
    assert actual["minimum_rest_minutes"] is None
    assert actual["venue_utilization_percent"] is None
    assert actual["excluded_participant_ids"] == ["A", "B"]
    assert actual["matches_played_per_participant"] == {"A": 0, "B": 0}


def test_scheduled_but_unfinished_matches_do_not_count_as_played():
    people = [participant("A"), participant("B")]
    matches = [match("M001", "A", "B")]
    schedule = {
        "assignments": [{"match_id": "M001", "venue_id": "V001", "slot": 1}],
        "unscheduled_match_ids": [], "deferred_match_ids": [],
    }
    venues = [{"venue_id": "V001", "available_slots": [1, 2]}]
    actual = metrics.calculate_metrics(people, matches, {}, schedule, venues, config())
    assert actual["tournament_duration_minutes"] == 60
    assert actual["venue_utilization_percent"] == 50
    assert actual["completed_match_count"] == 0
    assert actual["excluded_participant_ids"] == ["A", "B"]


def test_fractional_rest_and_non_hour_match_duration():
    people = [participant(item) for item in ["A", "B", "C", "D"]]
    matches = [
        match("M001", "A", "B"), match("M002", "A", "C"),
        match("M003", "B", "C"), match("M004", "C", "D"),
    ]
    venue = {"venue_id": "V001", "available_slots": list(range(10))}
    schedule = {
        "assignments": [
            {"match_id": "M001", "venue_id": "V001", "slot": 0},
            {"match_id": "M002", "venue_id": "V001", "slot": 2},
            {"match_id": "M003", "venue_id": "V001", "slot": 4},
            {"match_id": "M004", "venue_id": "V001", "slot": 7},
        ],
        "unscheduled_match_ids": [], "deferred_match_ids": [],
    }
    outcomes = {item["match_id"]: result(item) for item in matches}
    settings = config(10, 90)
    settings["slot_duration_minutes"] = 50
    actual = metrics.calculate_metrics(people, matches, outcomes, schedule, [venue], settings)
    assert actual["mean_rest_minutes"] == 47.5
    assert actual["minimum_rest_minutes"] == 10
    assert actual["excluded_participant_ids"] == ["D"]
    assert actual["tournament_duration_minutes"] == 440
    assert actual["venue_utilization_percent"] == 72


def test_real_scheduler_partial_output():
    people = [participant(item) for item in ["A", "B", "C", "D"]]
    matches = [match("M001", "A", "B"), match("M002", "C", "D")]
    venues = [{"venue_id": "V001", "name": "Court", "available_slots": [0]}]
    schedule = scheduling.schedule_matches(matches, venues, config(1), [], empty_schedule())
    actual = metrics.calculate_metrics(people, matches, {}, schedule, venues, config(1))
    assert actual["generated_match_count"] == 2
    assert actual["scheduled_match_count"] == 1
    assert actual["unscheduled_match_count"] == 1
    assert actual["venue_utilization_percent"] == 100


def test_lecturer_eight_team_group_to_knockout_scenario():
    ids = [f"P{number:03d}" for number in range(1, 9)]
    people = [participant(item) for item in ids]
    matches = []
    for group in (ids[:4], ids[4:]):
        for first in range(len(group)):
            for second in range(first + 1, len(group)):
                matches.append(match(f"M{len(matches) + 1:03d}", group[first], group[second]))
    venues = [
        {"venue_id": "V001", "name": "Court 1", "available_slots": list(range(40))},
        {"venue_id": "V002", "name": "Court 2", "available_slots": list(range(40))},
    ]
    settings = config(40)
    settings["minimum_rest_minutes"] = 60
    schedule = scheduling.schedule_matches(matches, venues, settings, [], empty_schedule())
    group_ids = [item["match_id"] for item in matches]
    semifinal_one = match("M013", "P001", "P006")
    semifinal_two = match("M014", "P005", "P002")
    semifinal_one["depends_on"] = group_ids
    semifinal_two["depends_on"] = group_ids
    matches.extend([semifinal_one, semifinal_two])
    schedule = scheduling.schedule_matches(matches, venues, settings, group_ids, schedule)
    final = match("M015", "P001", "P005")
    final["depends_on"] = ["M013", "M014"]
    matches.append(final)
    schedule = scheduling.schedule_matches(
        matches, venues, settings, group_ids + ["M013", "M014"], schedule
    )
    outcomes = {item["match_id"]: result(item) for item in matches}
    actual = metrics.calculate_metrics(people, matches, outcomes, schedule, venues, settings)
    assert actual["generated_match_count"] == 15
    assert actual["scheduled_match_count"] == 15
    assert actual["unscheduled_match_count"] == 0
    assert actual["completed_match_count"] == 15
    assert actual["minimum_rest_minutes"] >= 60
    assert actual["excluded_participant_ids"] == []
    assert actual["venue_utilization_percent"] == 18.75
    assert actual["matches_played_per_participant"] == {
        "P001": 5, "P002": 4, "P003": 3, "P004": 3,
        "P005": 5, "P006": 4, "P007": 3, "P008": 3,
    }


def test_reject_invalid_schedule_and_results():
    people = [participant("A"), participant("B")]
    matches = [match("M001", "A", "B"), match("M002", "A", "B")]
    venues = [{"venue_id": "V001", "available_slots": [0, 1]}]
    assigned = {"match_id": "M001", "venue_id": "V001", "slot": 0}
    schedule = {
        "assignments": [assigned], "unscheduled_match_ids": ["M002"],
        "deferred_match_ids": [],
    }
    duplicate = dict(schedule, assignments=[assigned, assigned])
    expect_value_error(people, matches, {}, duplicate, venues, config(2))
    outside = dict(schedule, assignments=[dict(assigned, slot=2)])
    expect_value_error(people, matches, {}, outside, venues, config(2))
    unavailable = dict(schedule, assignments=[dict(assigned, slot=1)])
    expect_value_error(
        people, matches, {}, unavailable, [{"venue_id": "V001", "available_slots": [0]}],
        config(2),
    )
    expect_value_error(people, matches, {"M002": result(matches[1])}, schedule, venues, config(2))
    expect_value_error(people, matches, {"M999": result(matches[0])}, schedule, venues, config(2))
    invalid_result = dict(result(matches[0]), scores={"A": 1, "C": 0})
    expect_value_error(people, matches, {"M001": invalid_result}, schedule, venues, config(2))


def test_reject_overlaps_and_invalid_records():
    people = [participant(item) for item in ["A", "B", "C", "D"]]
    matches = [match("M001", "A", "B"), match("M002", "A", "C")]
    venues = [
        {"venue_id": "V001", "available_slots": [0, 1]},
        {"venue_id": "V002", "available_slots": [0, 1]},
    ]
    schedule = {
        "assignments": [
            {"match_id": "M001", "venue_id": "V001", "slot": 0},
            {"match_id": "M002", "venue_id": "V002", "slot": 0},
        ],
        "unscheduled_match_ids": [], "deferred_match_ids": [],
    }
    expect_value_error(people, matches, {}, schedule, venues, config(2))
    duplicate_people = [participant("A"), participant("A")]
    expect_value_error(duplicate_people, [], {}, empty_schedule(), venues, config(2))
    bad_slots = [{"venue_id": "V001", "available_slots": [0, 0]}]
    expect_value_error(people, [], {}, empty_schedule(), bad_slots, config(2))


if __name__ == "__main__":
    tests = [
        test_metrics_from_partial_tournament,
        test_empty_schedule_and_no_available_venues,
        test_scheduled_but_unfinished_matches_do_not_count_as_played,
        test_fractional_rest_and_non_hour_match_duration,
        test_real_scheduler_partial_output,
        test_lecturer_eight_team_group_to_knockout_scenario,
        test_reject_invalid_schedule_and_results,
        test_reject_overlaps_and_invalid_records,
    ]
    for test in tests:
        test()
    print(f"{len(tests)} metrics checks passed.")

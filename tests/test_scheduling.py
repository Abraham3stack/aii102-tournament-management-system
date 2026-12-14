"""Focused scheduling checks; run with PYTHONPATH=. python3 tests/test_scheduling.py."""

from copy import deepcopy

from scheduling import schedule_matches


def match(match_id, participants, depends_on=None):
    return {
        "match_id": match_id,
        "participant_ids": participants,
        "depends_on": depends_on if depends_on is not None else [],
    }


def venue(venue_id, slots):
    return {"venue_id": venue_id, "name": venue_id, "available_slots": slots}


def config(horizon=5, duration=60, rest=0):
    return {
        "horizon_slots": horizon,
        "slot_duration_minutes": 60,
        "match_duration_minutes": duration,
        "minimum_rest_minutes": rest,
    }


def empty_schedule():
    return {"assignments": [], "unscheduled_match_ids": [], "deferred_match_ids": []}


def test_generated_order_and_venue_order():
    matches = [match("M002", ["A", "B"]), match("M001", ["C", "D"])]
    venues = [venue("V002", [0, 1]), venue("V001", [0, 1])]
    result = schedule_matches(matches, venues, config(2), [], empty_schedule())
    assert result["assignments"] == [
        {"match_id": "M002", "venue_id": "V001", "slot": 0},
        {"match_id": "M001", "venue_id": "V002", "slot": 0},
    ]


def test_venue_conflict_and_duration():
    matches = [match("M001", ["A", "B"]), match("M002", ["C", "D"])]
    result = schedule_matches(
        matches, [venue("V001", [0, 1, 2, 3])], config(4, duration=90),
        [], empty_schedule()
    )
    assert [item["slot"] for item in result["assignments"]] == [0, 2]


def test_participant_conflict_across_venues():
    matches = [match("M001", ["A", "B"]), match("M002", ["A", "C"])]
    venues = [venue("V001", [0, 1]), venue("V002", [0, 1])]
    result = schedule_matches(matches, venues, config(2), [], empty_schedule())
    assert [item["slot"] for item in result["assignments"]] == [0, 1]


def test_rest_is_measured_from_match_end():
    matches = [match("M001", ["A", "B"]), match("M002", ["A", "C"])]
    result = schedule_matches(
        matches, [venue("V001", [0, 1, 2, 3])], config(4, 90, 30),
        [], empty_schedule()
    )
    assert [item["slot"] for item in result["assignments"]] == [0, 2]


def test_availability_and_horizon_report_unscheduled():
    matches = [match("M001", ["A", "B"]), match("M002", ["C", "D"])]
    result = schedule_matches(
        matches, [venue("V001", [0, 2, 3])], config(4, duration=90),
        [], empty_schedule()
    )
    assert result["assignments"] == [
        {"match_id": "M001", "venue_id": "V001", "slot": 2}
    ]
    assert result["unscheduled_match_ids"] == ["M002"]
    assert result["deferred_match_ids"] == []


def test_unresolved_and_incomplete_matches_are_deferred():
    matches = [
        match("M001", ["A", None]),
        match("M002", ["B", "C"], ["M000"]),
    ]
    result = schedule_matches(
        matches, [venue("V001", [0])], config(1), [], empty_schedule()
    )
    assert result["assignments"] == []
    assert result["deferred_match_ids"] == ["M001", "M002"]


def test_later_round_preserves_assignments_and_rest():
    first = match("M001", ["A", "B"])
    final = match("M002", ["A", "C"], ["M001"])
    venues = [venue("V001", [0, 1, 2]), venue("V002", [0, 1, 2])]
    settings = config(3, rest=60)
    previous = schedule_matches([first, final], venues, settings, [], empty_schedule())
    saved = deepcopy(previous)
    result = schedule_matches([first, final], venues, settings, ["M001"], previous)
    assert previous == saved
    assert result["assignments"] == [
        {"match_id": "M001", "venue_id": "V001", "slot": 0},
        {"match_id": "M002", "venue_id": "V001", "slot": 2},
    ]
    assert result["deferred_match_ids"] == []
    assert schedule_matches([first, final], venues, settings, ["M001"], result) == result


def test_later_round_starts_after_all_prerequisites():
    first = match("M001", ["A", "B"])
    final = match("M002", ["C", "D"], ["M001"])
    previous = {
        "assignments": [{"match_id": "M001", "venue_id": "V001", "slot": 2}],
        "unscheduled_match_ids": [],
        "deferred_match_ids": [],
    }
    venues = [venue("V001", [0, 1, 2, 3]), venue("V002", [0, 1, 2, 3])]
    result = schedule_matches([first, final], venues, config(4), ["M001"], previous)
    assert result["assignments"][-1] == {
        "match_id": "M002", "venue_id": "V001", "slot": 3
    }


def test_rest_is_checked_on_both_sides_of_an_existing_match():
    first = match("M001", ["A", "B"])
    second = match("M002", ["A", "C"])
    previous = {
        "assignments": [{"match_id": "M001", "venue_id": "V001", "slot": 2}],
        "unscheduled_match_ids": [],
        "deferred_match_ids": [],
    }
    venues = [venue("V001", [1, 2, 3, 4]), venue("V002", [1, 3, 4])]
    result = schedule_matches([first, second], venues, config(5, rest=60), [], previous)
    assert result["assignments"][-1] == {
        "match_id": "M002", "venue_id": "V001", "slot": 4
    }


def test_unscheduled_match_can_be_retried_without_duplicate_status():
    first = match("M001", ["A", "B"])
    previous = {
        "assignments": [],
        "unscheduled_match_ids": ["M001"],
        "deferred_match_ids": [],
    }
    result = schedule_matches(
        [first], [venue("V001", [0])], config(1), [], previous
    )
    assert result["assignments"] == [
        {"match_id": "M001", "venue_id": "V001", "slot": 0}
    ]
    assert result["unscheduled_match_ids"] == []


def test_completely_unavailable_venue_reports_unscheduled():
    result = schedule_matches(
        [match("M001", ["A", "B"])], [venue("V001", [])],
        config(1), [], empty_schedule()
    )
    assert result["unscheduled_match_ids"] == ["M001"]


def test_missing_earlier_match_is_an_error():
    previous = {
        "assignments": [{"match_id": "M001", "venue_id": "V001", "slot": 0}],
        "unscheduled_match_ids": [],
        "deferred_match_ids": [],
    }
    try:
        schedule_matches(
            [match("M002", ["A", "C"])], [venue("V001", [0, 1])],
            config(2), ["M001"], previous
        )
    except ValueError:
        return
    raise AssertionError("Missing earlier match record should raise ValueError")


def test_invalid_schedule_data_is_rejected():
    try:
        schedule_matches(
            [match("M001", ["A", "A"])], [venue("V001", [0])],
            config(1), [], empty_schedule()
        )
    except ValueError:
        return
    raise AssertionError("A match with duplicate participants should be rejected")


def test_completed_match_without_assignment_is_rejected():
    try:
        schedule_matches(
            [match("M001", ["A", "B"])], [venue("V001", [0])],
            config(1), ["M001"], empty_schedule()
        )
    except ValueError:
        return
    raise AssertionError("An unscheduled match cannot already be completed")


def test_existing_assignment_before_prerequisite_is_rejected():
    matches = [
        match("M001", ["A", "B"]),
        match("M002", ["C", "D"], ["M001"]),
    ]
    previous = {
        "assignments": [
            {"match_id": "M001", "venue_id": "V001", "slot": 1},
            {"match_id": "M002", "venue_id": "V001", "slot": 0},
        ],
        "unscheduled_match_ids": [],
        "deferred_match_ids": [],
    }
    try:
        schedule_matches(
            matches, [venue("V001", [0, 1])], config(2), ["M001"], previous
        )
    except ValueError:
        return
    raise AssertionError("An assignment cannot precede its prerequisite")


def test_existing_assignment_with_incomplete_prerequisite_is_rejected():
    matches = [
        match("M001", ["A", "B"]),
        match("M002", ["C", "D"], ["M001"]),
    ]
    previous = {
        "assignments": [
            {"match_id": "M001", "venue_id": "V001", "slot": 0},
            {"match_id": "M002", "venue_id": "V001", "slot": 1},
        ],
        "unscheduled_match_ids": [],
        "deferred_match_ids": [],
    }
    saved = deepcopy(previous)
    try:
        schedule_matches(matches, [venue("V001", [0, 1])], config(2), [], previous)
    except ValueError as error:
        assert "completed prerequisites" in str(error)
        assert previous == saved
        return
    raise AssertionError("An assigned match cannot have an incomplete prerequisite")


def test_existing_assignment_with_unresolved_participant_is_rejected():
    previous = {
        "assignments": [{"match_id": "M001", "venue_id": "V001", "slot": 0}],
        "unscheduled_match_ids": [],
        "deferred_match_ids": [],
    }
    try:
        schedule_matches(
            [match("M001", ["A", None])], [venue("V001", [0])],
            config(1), [], previous
        )
    except ValueError as error:
        assert "two participants" in str(error)
        return
    raise AssertionError("An assigned match cannot have an unresolved participant")


if __name__ == "__main__":
    tests = [
        test_generated_order_and_venue_order,
        test_venue_conflict_and_duration,
        test_participant_conflict_across_venues,
        test_rest_is_measured_from_match_end,
        test_availability_and_horizon_report_unscheduled,
        test_unresolved_and_incomplete_matches_are_deferred,
        test_later_round_preserves_assignments_and_rest,
        test_later_round_starts_after_all_prerequisites,
        test_rest_is_checked_on_both_sides_of_an_existing_match,
        test_unscheduled_match_can_be_retried_without_duplicate_status,
        test_completely_unavailable_venue_reports_unscheduled,
        test_missing_earlier_match_is_an_error,
        test_invalid_schedule_data_is_rejected,
        test_completed_match_without_assignment_is_rejected,
        test_existing_assignment_before_prerequisite_is_rejected,
        test_existing_assignment_with_incomplete_prerequisite_is_rejected,
        test_existing_assignment_with_unresolved_participant_is_rejected,
    ]
    for test in tests:
        test()
    print(f"{len(tests)} scheduling checks passed.")

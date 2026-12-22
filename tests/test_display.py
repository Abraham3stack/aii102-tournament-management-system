"""Display checks; run with PYTHONPATH=. python3 -B tests/test_display.py."""

from contextlib import redirect_stdout
from io import StringIO

import display
import fixtures
import knockout
import rankings
import results


def output(function, *args):
    buffer = StringIO()
    with redirect_stdout(buffer):
        function(*args)
    return buffer.getvalue()


def expect_value_error(function, *args):
    try:
        output(function, *args)
    except ValueError:
        return
    raise AssertionError("Expected ValueError.")


def test_participants_groups_and_unavailable_names():
    participants = [
        {"participant_id": "A", "name": "Alpha"},
        {"participant_id": "B", "name": "Beta"},
    ]
    text = output(display.show_participants, participants)
    assert "A: Alpha" in text and "B: Beta" in text
    text = output(display.show_groups, [
        {"group_id": "G001", "participant_ids": ["A", "B"]},
        {"group_id": "G002", "participant_ids": ["C"]},
    ], participants)
    assert "G001" in text and "A: Alpha" in text and "C: Unavailable" in text
    assert "None" in output(display.show_participants, [])
    expect_value_error(display.show_groups, None, participants)


def test_fixtures_results_and_schedule_statuses():
    matches = fixtures.generate_round_robin_fixtures(["A", "B", "C"], 1)["matches"]
    schedule = {
        "assignments": [{"match_id": "M001", "venue_id": "V001", "slot": 0}],
        "unscheduled_match_ids": ["M002"], "deferred_match_ids": ["M003"],
    }
    text = output(display.show_fixtures, matches, schedule)
    assert "M001: A vs B | scheduled; venue V001; slot 0" in text
    assert "M002: A vs C | unscheduled" in text
    assert "M003: B vs C | deferred" in text
    result = results.create_result(matches[0], 3, 1, 1)
    text = output(display.show_results, matches, {"M001": result})
    assert "M001: A 3 - 1 B | winner: A" in text
    assert "M002: No result" in text and "M003: No result" in text
    expect_value_error(display.show_fixtures, matches, {})
    expect_value_error(
        display.show_fixtures, matches, dict(schedule, deferred_match_ids=["M002"])
    )
    expect_value_error(display.show_results, matches, {"M001": {}})


def test_standings_bracket_and_summary():
    match = fixtures.generate_round_robin_fixtures(["A", "B"], 1)["matches"][0]
    outcome = results.create_result(match, 1, 0, 1)
    standings = rankings.calculate_standings(["A", "B"], [match], {"M001": outcome})
    text = output(display.show_standings, standings)
    assert "Rank | Participant" in text and "1 | A | 1 | 1 | 0 | 0 | 1 | 0 | 1 | 3" in text
    created = knockout.create_bracket([
        {"participant_id": item, "group_id": None} for item in ("A", "B", "C")
    ], "knockout", 1)
    text = output(display.show_bracket, created["bracket"])
    assert "Round 1" in text and "Bye: A" in text and "Champion: Unavailable" in text
    text = output(display.show_summary, None, {"completed_match_count": 1, "mean_rest_minutes": None})
    assert "Champion: Unavailable" in text and "completed_match_count: 1" in text
    assert "mean_rest_minutes: Unavailable" in text
    assert "Error: problem" in output(display.show_error, "problem")
    expect_value_error(display.show_bracket, {})
    expect_value_error(display.show_summary, None, [])


if __name__ == "__main__":
    tests = [
        test_participants_groups_and_unavailable_names,
        test_fixtures_results_and_schedule_statuses,
        test_standings_bracket_and_summary,
    ]
    for test in tests:
        test()
    print(f"{len(tests)} display checks passed.")

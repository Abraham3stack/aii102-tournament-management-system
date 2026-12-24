"""Result checks; run with PYTHONPATH=. python3 -B tests/test_results.py."""

import random
from copy import deepcopy
from unittest.mock import patch

import fixtures
import main
import results


def expect_value_error(function, *args):
    try:
        function(*args)
    except ValueError:
        return
    raise AssertionError("Expected ValueError.")


def test_manual_result_records_and_validation():
    match = fixtures.generate_round_robin_fixtures(["A", "B"], 1)["matches"][0]
    original = deepcopy(match)
    assert results.create_result(match, 3, 1, 1) == {
        "result_id": "R001", "match_id": "M001", "scores": {"A": 3, "B": 1},
        "winner_id": "A", "tie_break_method": None,
    }
    assert results.create_result(match, 0, 2, 1000)["winner_id"] == "B"
    draw = results.create_result(match, 2, 2, 5)
    assert draw["winner_id"] is None and draw["tie_break_method"] is None
    assert match == original
    for score_a, score_b, number in [
        (-1, 0, 1), (0, -1, 1), (True, 0, 1), (0, 1.0, 1),
        (0, 0, 0), (0, 0, True),
    ]:
        expect_value_error(results.create_result, match, score_a, score_b, number)
    for bad_match in [
        None, {}, {"match_id": "", "participant_ids": ["A", "B"]},
        {"match_id": "M1", "participant_ids": ["A", None]},
        {"match_id": "M1", "participant_ids": ["A", "A"]},
        {"match_id": "M1", "participant_ids": ["A"]},
    ]:
        expect_value_error(results.create_result, bad_match, 1, 0, 1)


def test_random_results_are_seeded_and_isolated():
    matches = fixtures.generate_round_robin_fixtures(["A", "B", "C"], 1)["matches"]
    original = deepcopy(matches)
    global_state = random.getstate()
    generated = results.generate_random_results(matches, {}, random.Random(17), 998)
    assert generated == results.generate_random_results(matches, {}, random.Random(17), 998)
    assert random.getstate() == global_state and matches == original
    expected_rng = random.Random(17)
    for number, match in enumerate(matches, 998):
        result = generated[match["match_id"]]
        assert result["result_id"] == f"R{number:03d}"
        assert list(result["scores"].values()) == [
            expected_rng.randint(0, 5), expected_rng.randint(0, 5)
        ]
    fixed = results.generate_random_results(
        matches, {"random_score_min": 7, "random_score_max": 7}, random.Random(1), 1
    )
    assert all(list(item["scores"].values()) == [7, 7] for item in fixed.values())
    assert results.generate_random_results([], {}, random.Random(0), 1) == {}


def test_invalid_random_inputs_do_not_consume_rng():
    match = fixtures.generate_round_robin_fixtures(["A", "B"], 1)["matches"][0]
    rng = random.Random(3)
    state = rng.getstate()
    for matches, config, generator, number in [
        (None, {}, rng, 1), ([match, match], {}, rng, 1),
        ([match, {"match_id": "M2", "participant_ids": ["A", None]}], {}, rng, 1),
        ([match], None, rng, 1), ([match], {"random_score_min": -1}, rng, 1),
        ([match], {"random_score_min": 3, "random_score_max": 2}, rng, 1),
        ([match], {"random_score_max": True}, rng, 1),
        ([match], {}, random, 1), ([match], {}, rng, 0),
    ]:
        expect_value_error(results.generate_random_results, matches, config, generator, number)
        assert rng.getstate() == state


def test_coordinator_scores_only_scheduled_matches_in_both_modes():
    matches = fixtures.generate_round_robin_fixtures(["A", "B", "C"], 1)["matches"]
    schedule = {"assignments": [{"match_id": "M002"}]}
    for mode in ("manual", "random"):
        collected = {}
        with patch("input_handler.collect_manual_scores", return_value=(2, 1)) as prompt:
            next_number = main._collect_results(
                matches, schedule, {"result_mode": mode}, random.Random(4), collected, 9
            )
        assert list(collected) == ["M002"]
        assert collected["M002"]["result_id"] == "R009" and next_number == 10
        assert prompt.call_count == (1 if mode == "manual" else 0)


if __name__ == "__main__":
    tests = [
        test_manual_result_records_and_validation,
        test_random_results_are_seeded_and_isolated,
        test_invalid_random_inputs_do_not_consume_rng,
        test_coordinator_scores_only_scheduled_matches_in_both_modes,
    ]
    for test in tests:
        test()
    print(f"{len(tests)} result checks passed.")

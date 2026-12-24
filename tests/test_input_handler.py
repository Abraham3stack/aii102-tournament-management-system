"""Input checks; run with PYTHONPATH=. python3 -B tests/test_input_handler.py."""

from contextlib import ExitStack
from copy import deepcopy
from unittest.mock import patch

import input_handler
import main
import participants
if __package__:
    from . import test_main
else:
    import test_main
import tournament_formats


def collect(values):
    with patch("builtins.input", side_effect=values), patch("builtins.print") as output:
        result = input_handler.collect_tournament_input()
    return result, output


def valid_inputs(format_name="league", result_mode="random"):
    return [
        "2", "A", "Alpha", "B", "Beta", format_name, "1", "7", result_mode,
        "4", "", "", "0", "", "", "1", "Court", "0,1,2,3",
    ]


def test_valid_defaults_and_actual_coordinator_validation():
    data, output = collect(valid_inputs())
    assert not output.called
    assert data == {
        "participants": [
            {"participant_id": "A", "name": "Alpha"},
            {"participant_id": "B", "name": "Beta"},
        ],
        "venue_details": [{"name": "Court", "available_slots": [0, 1, 2, 3]}],
        "config": {
            "format": "league", "group_count": 1, "random_seed": 7,
            "result_mode": "random", "horizon_slots": 4,
            "slot_duration_minutes": 60, "match_duration_minutes": 60,
            "minimum_rest_minutes": 0, "random_score_min": 0, "random_score_max": 5,
        },
    }
    participants.validate_participants(data["participants"])
    venues = main.assign_venue_ids(data["venue_details"])
    assert tournament_formats.validate_tournament_config(
        data["config"], data["participants"], venues
    ) == data["config"]


def test_invalid_values_reprompt_and_group_boundaries():
    answers = [
        "1", "four", "4", "A", "Alpha", "A", "Another", "B", "ALPHA",
        "B", "Beta", "C", "Gamma", "D", "Delta",
        "bad", "group_to_knockout", "1", "3", "2", "bad", "-3",
        "maybe", "manual", "0", "3", "0", "", "90", "-1", "0",
        "6", "", "5", "6", "1", " ", " Court ",
        "0,0", "0,3", "0,x", "0,2",
    ]
    data, output = collect(answers)
    assert output.call_count >= 13
    assert data["config"] == {
        "format": "group_to_knockout", "group_count": 2, "random_seed": -3,
        "result_mode": "manual", "horizon_slots": 3, "slot_duration_minutes": 60,
        "match_duration_minutes": 90, "minimum_rest_minutes": 0,
        "random_score_min": 6, "random_score_max": 6,
    }
    assert data["venue_details"] == [{"name": "Court", "available_slots": [0, 2]}]
    assert len(data["participants"]) == 4
    venues = main.assign_venue_ids(data["venue_details"])
    tournament_formats.validate_tournament_config(data["config"], data["participants"], venues)


def test_small_group_format_reprompts_and_empty_availability():
    answers = valid_inputs("group_to_knockout")
    answers.insert(6, "knockout")
    answers[-1] = ""
    data, output = collect(answers)
    assert data["config"]["format"] == "knockout"
    assert data["venue_details"][0]["available_slots"] == []
    assert output.called


def test_participant_retry_is_nonmutating_and_eof_propagates():
    original = [{"participant_id": "A", "name": "Alpha"}]
    saved = deepcopy(original)
    with patch("builtins.input", side_effect=["A", "Beta", "B", " Beta "]), patch("builtins.print"):
        result = input_handler.collect_participant_record(original)
    assert original == saved
    assert result[-1] == {"participant_id": "B", "name": "Beta"}
    with patch("builtins.input", side_effect=EOFError):
        try:
            input_handler.collect_participant_record(original)
        except EOFError:
            pass
        else:
            raise AssertionError("EOFError must propagate.")


def test_manual_scores_and_tied_winner_retry():
    match = {"participant_ids": [" A ", "B"]}
    with patch("builtins.input", side_effect=["bad", "-1", "0", "2"]), patch("builtins.print") as out:
        assert input_handler.collect_manual_scores(match) == (0, 2)
        assert out.call_count == 2
    with patch("builtins.input", side_effect=["A", "C", " A "]), patch("builtins.print") as out:
        assert input_handler.collect_manual_knockout_winner(match) == " A "
        assert out.call_count == 2
    for invalid in [None, {}, {"participant_ids": ["A", "A"]}, {"participant_ids": ["A", None]}]:
        for function in (input_handler.collect_manual_scores, input_handler.collect_manual_knockout_winner):
            try:
                function(invalid)
            except ValueError:
                continue
            raise AssertionError("Invalid match was accepted.")


def test_real_input_and_participants_reach_application_exports():
    original_collect = input_handler.collect_tournament_input
    original_validate = participants.validate_participants
    with ExitStack() as stack:
        mocks = test_main.setup_mocks(stack, test_main.tournament_input("league"))
        mocks["input_handler.collect_tournament_input"].side_effect = original_collect
        mocks["participants.validate_participants"].side_effect = original_validate
        stack.enter_context(patch("builtins.input", side_effect=valid_inputs()))
        stack.enter_context(patch("builtins.print"))
        main.run_application("test-output")
        export_args = mocks["file_handler.export_tournament_outputs"].call_args.args
        matches, outcomes = export_args[:2]
        directory = export_args[8]
        assert directory == "test-output"
        assert len(matches) == len(outcomes) == 1
        assert export_args[6] == "A"
        assert not mocks["display.show_error"].called


if __name__ == "__main__":
    tests = [
        test_valid_defaults_and_actual_coordinator_validation,
        test_invalid_values_reprompt_and_group_boundaries,
        test_small_group_format_reprompts_and_empty_availability,
        test_participant_retry_is_nonmutating_and_eof_propagates,
        test_manual_scores_and_tied_winner_retry,
        test_real_input_and_participants_reach_application_exports,
    ]
    for test in tests:
        test()
    print(f"{len(tests)} input handler checks passed.")

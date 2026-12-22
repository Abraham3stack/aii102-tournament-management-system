"""Application checks; run with PYTHONPATH=. python3 -B tests/test_main.py."""

from contextlib import ExitStack
from copy import deepcopy
from unittest.mock import patch

import main


def tournament_input(format_name, mode="manual", horizon=20):
    return {
        "participants": [
            {"participant_id": f"P{number}", "name": f"Team {number}"}
            for number in range(1, 5)
        ],
        "venue_details": [{"name": "Court", "available_slots": list(range(horizon))}],
        "config": {
            "format": format_name, "group_count": 2, "random_seed": 7,
            "result_mode": mode, "horizon_slots": horizon,
            "minimum_rest_minutes": 0,
        },
    }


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


def make_result(match, score_a, score_b, number):
    first, second = match["participant_ids"]
    winner = first if score_a > score_b else second if score_b > score_a else None
    return {
        "result_id": f"R{number:03d}", "match_id": match["match_id"],
        "scores": {first: score_a, second: score_b},
        "winner_id": winner, "tie_break_method": None,
    }


def random_results(matches, config, rng, first_number):
    generated = {}
    for number, match in enumerate(matches, first_number):
        generated[match["match_id"]] = make_result(
            match, rng.randint(config["random_score_min"], config["random_score_max"]),
            rng.randint(config["random_score_min"], config["random_score_max"]), number,
        )
    return generated


def calculate_standings(ids, matches, outcomes):
    assert set(outcomes) == {match["match_id"] for match in matches}
    return [
        {
            "participant_id": participant_id, "rank": number,
            "played": sum(participant_id in match["participant_ids"] for match in matches),
        }
        for number, participant_id in enumerate(ids, 1)
    ]


def champion(format_name, standings, bracket, matches, outcomes):
    if format_name == "league":
        return standings[0]["participant_id"] if len(matches) == len(outcomes) else None
    return bracket["champion_id"] if bracket is not None else None


def setup_mocks(stack, data, scores=(2, 1)):
    mocks = {}
    patches = {
        "input_handler.collect_tournament_input": {"return_value": data},
        "input_handler.collect_manual_scores": {"return_value": scores},
        "input_handler.collect_manual_knockout_winner": {
            "side_effect": lambda match: match["participant_ids"][0]
        },
        "participants.validate_participants": {},
        "fixtures.generate_round_robin_fixtures": {"side_effect": fixture_records},
        "groups.allocate_groups": {"return_value": [
            {"group_id": "G001", "participant_ids": ["P1", "P2"]},
            {"group_id": "G002", "participant_ids": ["P3", "P4"]},
        ]},
        "groups.validate_group_to_knockout": {},
        "results.create_result": {"side_effect": make_result},
        "results.generate_random_results": {"side_effect": random_results},
        "rankings.calculate_standings": {"side_effect": calculate_standings},
        "rankings.select_top_two": {
            "side_effect": lambda rows: [row["participant_id"] for row in rows[:2]]
        },
        "rankings.determine_champion": {"side_effect": champion},
    }
    for name in (
        "display.show_groups", "display.show_fixtures", "display.show_standings",
        "display.show_bracket", "display.show_error", "file_handler.export_match_results",
        "file_handler.export_standings_csv", "file_handler.export_schedule_csv",
        "file_handler.export_elimination_stages", "file_handler.export_tournament_summary",
    ):
        patches[name] = {}
    for name, options in patches.items():
        mocks[name] = stack.enter_context(patch(name, **options))
    return mocks


def test_venue_ids_and_invalid_input():
    details = [{"name": "First", "available_slots": [1, 0]}, {"name": "Second", "available_slots": []}]
    original = deepcopy(details)
    venues = main.assign_venue_ids(details)
    assert details == original
    assert venues == [
        {"venue_id": "V001", "name": "First", "available_slots": [1, 0]},
        {"venue_id": "V002", "name": "Second", "available_slots": []},
    ]
    for invalid in [None, [{}], [{"name": " ", "available_slots": []}],
                    [{"name": "Court", "available_slots": [0, 0]}],
                    [{"name": "Court", "available_slots": [True]}]]:
        try:
            main.assign_venue_ids(invalid)
        except ValueError:
            continue
        raise AssertionError("Invalid venue details were accepted.")


def test_league_and_partial_schedule():
    for horizon, expected_count in [(20, 6), (1, 1)]:
        with ExitStack() as stack:
            mocks = setup_mocks(stack, tournament_input("league", horizon=horizon))
            main.run_application("test-output")
            match_args = mocks["file_handler.export_match_results"].call_args.args
            matches, outcomes, directory = match_args
            assert directory == "test-output"
            assert len(matches) == 6 and len(outcomes) == expected_count
            assert mocks["input_handler.collect_manual_scores"].call_count == expected_count
            assert not mocks["groups.allocate_groups"].called
            assert not mocks["file_handler.export_elimination_stages"].called
            schedule = mocks["file_handler.export_schedule_csv"].call_args.args[0]
            assert len(schedule["unscheduled_match_ids"]) == 6 - expected_count
            champion_id, values, _ = mocks["file_handler.export_tournament_summary"].call_args.args
            assert champion_id == ("P1" if horizon == 20 else None)
            assert values["completed_match_count"] == expected_count
            assert mocks["display.show_error"].called == (horizon == 1)


def test_pure_knockout_byes_manual_draws_and_preserved_schedule():
    data = tournament_input("knockout")
    data["participants"].append({"participant_id": "P5", "name": "Team 5"})
    with ExitStack() as stack:
        mocks = setup_mocks(stack, data, scores=(1, 1))
        schedule_inputs = []
        schedules = []
        real_schedule = main.scheduling.schedule_matches

        def capture_schedule(*args):
            schedule_inputs.append(deepcopy(args[4]))
            scheduled = real_schedule(*args)
            schedules.append(deepcopy(scheduled))
            return scheduled

        with patch("main.scheduling.schedule_matches", side_effect=capture_schedule):
            main.run_application()
        assert [len(schedule["assignments"]) for schedule in schedules] == [1, 3, 4]
        for index in range(1, len(schedules)):
            previous = schedules[index - 1]["assignments"]
            assert schedule_inputs[index]["assignments"] == previous
            assert schedules[index]["assignments"][:len(previous)] == previous
        exported_schedule = mocks["file_handler.export_schedule_csv"].call_args.args[0]
        assert exported_schedule["assignments"] == schedules[-1]["assignments"]
        matches, outcomes, _ = mocks["file_handler.export_match_results"].call_args.args
        assert len(matches) == len(outcomes) == 4
        assert [outcomes[item["match_id"]]["result_id"] for item in matches] == [
            "R001", "R002", "R003", "R004"
        ]
        assert all(result["tie_break_method"] == "manual_selection" for result in outcomes.values())
        assert mocks["input_handler.collect_manual_knockout_winner"].call_count == 4
        bracket = mocks["file_handler.export_elimination_stages"].call_args.args[0]
        assert len(bracket["rounds"][0]["bye_advances"]) == 3
        assert bracket["champion_id"] is not None
        assert not mocks["display.show_error"].called


def test_group_to_knockout_qualification_and_dependencies():
    with ExitStack() as stack:
        mocks = setup_mocks(stack, tournament_input("group_to_knockout"))
        snapshots = []
        real_schedule = main.scheduling.schedule_matches

        def capture_schedule(*args):
            snapshots.append(deepcopy(args))
            return real_schedule(*args)

        with patch("main.scheduling.schedule_matches", side_effect=capture_schedule):
            main.run_application()
        matches, outcomes, _ = mocks["file_handler.export_match_results"].call_args.args
        assert len(matches) == len(outcomes) == 5
        assert [match["participant_ids"] for match in matches[2:4]] == [
            ["P1", "P4"], ["P3", "P2"]
        ]
        assert all(match["depends_on"] == ["M001", "M002"] for match in matches[2:4])
        assert len(snapshots[1][0]) == 4
        assert snapshots[1][3] == ["M001", "M002"]
        assert mocks["display.show_standings"].call_count == 2
        assert mocks["file_handler.export_tournament_summary"].call_args.args[0] is not None


def test_incomplete_group_stage_stops_before_knockout():
    with ExitStack() as stack:
        mocks = setup_mocks(stack, tournament_input("group_to_knockout", horizon=1))
        main.run_application()
        matches, outcomes, _ = mocks["file_handler.export_match_results"].call_args.args
        assert len(matches) == 2 and len(outcomes) == 1
        assert not mocks["rankings.select_top_two"].called
        assert not mocks["file_handler.export_elimination_stages"].called
        assert mocks["file_handler.export_tournament_summary"].call_args.args[0] is None
        assert mocks["display.show_error"].called


def test_incomplete_knockout_round_does_not_advance():
    with ExitStack() as stack:
        mocks = setup_mocks(stack, tournament_input("knockout", horizon=1))
        main.run_application()
        matches, outcomes, _ = mocks["file_handler.export_match_results"].call_args.args
        assert len(matches) == 2 and len(outcomes) == 1
        bracket = mocks["file_handler.export_elimination_stages"].call_args.args[0]
        assert len(bracket["rounds"]) == 1 and bracket["champion_id"] is None
        assert mocks["file_handler.export_tournament_summary"].call_args.args[0] is None
        assert mocks["display.show_error"].called


def test_seeded_random_results_and_tie_breaks_are_reproducible():
    data = tournament_input("knockout", mode="random")
    data["config"].update(random_score_min=0, random_score_max=0)
    runs = []
    for _ in range(2):
        with ExitStack() as stack:
            mocks = setup_mocks(stack, deepcopy(data))
            main.run_application()
            outcomes = mocks["file_handler.export_match_results"].call_args.args[1]
            runs.append(deepcopy(outcomes))
            assert not mocks["input_handler.collect_manual_scores"].called
            assert all(result["tie_break_method"] == "seeded_random" for result in outcomes.values())
            assert mocks["results.generate_random_results"].call_count == 2
    assert runs[0] == runs[1]
    assert len(runs[0]) == 3


def test_errors_are_reported_and_placeholder_is_not_hidden():
    data = tournament_input("league")
    data["config"]["horizon_slots"] = 0
    with ExitStack() as stack:
        mocks = setup_mocks(stack, data)
        main.run_application()
        assert "horizon_slots" in mocks["display.show_error"].call_args.args[0]
        assert not mocks["file_handler.export_match_results"].called
    with patch("input_handler.collect_tournament_input", side_effect=EOFError):
        with patch("display.show_error") as show_error:
            main.run_application()
            assert "Input ended" in show_error.call_args.args[0]
    with ExitStack() as stack:
        mocks = setup_mocks(stack, tournament_input("league", mode="random"))
        mocks["results.generate_random_results"].return_value = {}
        mocks["results.generate_random_results"].side_effect = None
        main.run_application()
        assert "one result" in mocks["display.show_error"].call_args.args[0]
        assert not mocks["file_handler.export_match_results"].called
    with ExitStack() as stack:
        mocks = setup_mocks(stack, tournament_input("league"))
        mocks["file_handler.export_match_results"].side_effect = FileExistsError("Output exists.")
        main.run_application()
        assert mocks["display.show_error"].call_args.args == ("Output exists.",)
        assert not mocks["file_handler.export_schedule_csv"].called


def test_unfinished_result_error_propagates_through_main():
    answers = [
        "2", "A", "Alpha", "B", "Beta", "league", "1", "7", "random",
        "4", "", "", "0", "", "", "1", "Court", "0",
    ]
    with patch("builtins.input", side_effect=answers), patch("display.show_error") as show_error:
        try:
            main.run_application()
        except NotImplementedError as error:
            assert str(error) == "Random result generation is not implemented yet."
        else:
            raise AssertionError("The unfinished result dependency was hidden.")
        show_error.assert_not_called()


if __name__ == "__main__":
    tests = [
        test_venue_ids_and_invalid_input,
        test_league_and_partial_schedule,
        test_pure_knockout_byes_manual_draws_and_preserved_schedule,
        test_group_to_knockout_qualification_and_dependencies,
        test_incomplete_group_stage_stops_before_knockout,
        test_incomplete_knockout_round_does_not_advance,
        test_seeded_random_results_and_tie_breaks_are_reproducible,
        test_errors_are_reported_and_placeholder_is_not_hidden,
        test_unfinished_result_error_propagates_through_main,
    ]
    for test in tests:
        test()
    print(f"{len(tests)} main application checks passed.")

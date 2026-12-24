"""File checks; run with PYTHONPATH=. python3 -B tests/test_file_handler.py."""

import csv
import json
import os
from contextlib import contextmanager, redirect_stdout
from io import StringIO
from tempfile import TemporaryDirectory
from unittest.mock import patch

import file_handler
import fixtures
import knockout
import main
import rankings
import results


def expect_exception(exception, function, *args):
    try:
        function(*args)
    except exception:
        return
    raise AssertionError(f"Expected {exception.__name__}.")


def example_data():
    matches = fixtures.generate_round_robin_fixtures(["A", "B", "C"], 1)["matches"]
    outcome = results.create_result(matches[0], 3, 1, 1)
    outcomes = {"M001": outcome}
    schedule = {
        "assignments": [{"match_id": "M001", "venue_id": "V001", "slot": 0}],
        "unscheduled_match_ids": ["M002"], "deferred_match_ids": ["M003"],
    }
    standings = rankings.calculate_standings(["A", "B", "C"], matches[:1], outcomes)
    bracket = knockout.create_bracket([
        {"participant_id": item, "group_id": None} for item in ("A", "B", "C")
    ], "knockout", 4)["bracket"]
    return matches, outcomes, schedule, standings, bracket


def test_json_loading_and_invalid_inputs():
    with TemporaryDirectory() as directory:
        path = os.path.join(directory, "input.json")
        data = {"participants": [], "venue_details": [], "config": {"format": "league"}}
        with open(path, "w", encoding="utf-8") as file:
            json.dump(data, file)
        assert file_handler.load_tournament_input(path) == data
        with open(path, "w", encoding="utf-8") as file:
            file.write("{")
        expect_exception(json.JSONDecodeError, file_handler.load_tournament_input, path)
        with open(path, "w", encoding="utf-8") as file:
            file.write("{}")
        expect_exception(ValueError, file_handler.load_tournament_input, path)
        expect_exception(OSError, file_handler.load_tournament_input, os.path.join(directory, "missing"))


def test_exports_contents_headers_and_overwrite_protection():
    matches, outcomes, schedule, standings, bracket = example_data()
    with TemporaryDirectory() as directory:
        writers = [
            (file_handler.export_match_results, (matches, outcomes, directory), "match-results.json"),
            (file_handler.export_standings_csv, (standings, directory), "final-standings.csv"),
            (file_handler.export_schedule_csv, (schedule, matches, directory), "match-schedule.csv"),
            (file_handler.export_elimination_stages, (bracket, directory), "elimination-stages.json"),
            (file_handler.export_tournament_summary, (None, {"count": 1}, directory), "tournament-summary.json"),
        ]
        for writer, args, filename in writers:
            path = writer(*args)
            assert path == os.path.join(directory, filename)
            with open(path, "rb") as file:
                before = file.read()
            expect_exception(FileExistsError, writer, *args)
            with open(path, "rb") as file:
                assert file.read() == before
        for filename, expected in [
            ("match-results.json", outcomes), ("elimination-stages.json", bracket),
            ("tournament-summary.json", {"champion_id": None, "metrics": {"count": 1}}),
        ]:
            with open(os.path.join(directory, filename), encoding="utf-8") as file:
                assert json.load(file) == expected
        with open(os.path.join(directory, "final-standings.csv"), encoding="utf-8", newline="") as file:
            reader = csv.DictReader(file)
            assert reader.fieldnames == [
                "participant_id", "played", "wins", "draws", "losses", "scores_for",
                "scores_against", "score_difference", "points", "rank",
            ]
            rows = list(reader)
            assert rows[0]["participant_id"] == "A" and rows[0]["points"] == "3"
        with open(os.path.join(directory, "match-schedule.csv"), encoding="utf-8", newline="") as file:
            reader = csv.DictReader(file)
            assert reader.fieldnames == [
                "match_id", "participant_a", "participant_b", "stage",
                "group_id", "venue_id", "slot", "status",
            ]
            rows = list(reader)
            assert [row["status"] for row in rows] == ["scheduled", "unscheduled", "deferred"]
            assert rows[0]["venue_id"] == "V001" and rows[0]["slot"] == "0"
            assert rows[1]["venue_id"] == "" and rows[2]["slot"] == ""


def test_invalid_exports_leave_no_file():
    matches, outcomes, schedule, standings, bracket = example_data()
    with TemporaryDirectory() as directory:
        for function, args in [
            (file_handler.export_match_results, (matches, {"unknown": outcomes["M001"]}, directory)),
            (file_handler.export_match_results, (matches, {"M001": {}}, directory)),
            (file_handler.export_standings_csv, ([{"participant_id": "A"}], directory)),
            (file_handler.export_schedule_csv, ({"assignments": [], "unscheduled_match_ids": [],
                                                "deferred_match_ids": []}, matches, directory)),
            (file_handler.export_schedule_csv, (dict(schedule, deferred_match_ids=["M002"]), matches, directory)),
            (file_handler.export_elimination_stages, ({}, directory)),
            (file_handler.export_tournament_summary, ("", {}, directory)),
            (file_handler.export_tournament_summary, (None, {"bad": object()}, directory)),
        ]:
            expect_exception(ValueError, function, *args)
        assert os.listdir(directory) == []
        expect_exception(
            OSError, file_handler.export_match_results,
            matches, outcomes, os.path.join(directory, "missing"),
        )


def test_default_output_directory():
    with TemporaryDirectory() as directory:
        os.mkdir(os.path.join(directory, "outputs"))
        original_directory = os.getcwd()
        try:
            os.chdir(directory)
            path = file_handler.export_tournament_summary(None, {})
            assert path == os.path.join("outputs", "tournament-summary.json")
            with open(path, encoding="utf-8") as file:
                assert json.load(file) == {"champion_id": None, "metrics": {}}
        finally:
            os.chdir(original_directory)


def test_real_application_and_existing_outputs():
    answers = [
        "2", "A", "Alpha", "B", "Beta", "league", "1", "7", "random",
        "4", "", "", "0", "", "", "1", "Court", "0",
    ]
    with TemporaryDirectory() as directory:
        buffer = StringIO()
        with patch("builtins.input", side_effect=answers), redirect_stdout(buffer), \
                patch("file_handler.os.link", side_effect=AssertionError("hard links unavailable"), create=True):
            main.run_application(directory)
        text = buffer.getvalue()
        assert "Participants" in text and "A: Alpha" in text
        assert "Match results" in text and "M001: A " in text
        assert "Tournament summary" in text and "Champion:" in text
        assert set(os.listdir(directory)) == {
            "match-results.json", "match-schedule.csv", "final-standings.csv",
            "tournament-summary.json",
        }
        with open(os.path.join(directory, "match-results.json"), encoding="utf-8") as file:
            outcomes = json.load(file)
        with open(os.path.join(directory, "tournament-summary.json"), encoding="utf-8") as file:
            summary = json.load(file)
        assert summary["champion_id"] in ("A", "B")
        assert summary["metrics"]["completed_match_count"] == 1
        buffer = StringIO()
        with patch("builtins.input", side_effect=answers), redirect_stdout(buffer):
            main.run_application(directory)
        assert "Error:" in buffer.getvalue()
        with open(os.path.join(directory, "match-results.json"), encoding="utf-8") as file:
            assert json.load(file) == outcomes


def test_preexisting_destination_aborts_entire_export():
    answers = [
        "2", "A", "Alpha", "B", "Beta", "league", "1", "7", "random",
        "4", "", "", "0", "", "", "1", "Court", "0",
    ]
    for filename in (
        "match-results.json", "match-schedule.csv", "final-standings.csv",
        "tournament-summary.json",
    ):
        with TemporaryDirectory() as directory:
            path = os.path.join(directory, filename)
            with open(path, "w", encoding="utf-8") as file:
                file.write("existing")
            buffer = StringIO()
            with patch("builtins.input", side_effect=answers), redirect_stdout(buffer):
                main.run_application(directory)
            assert "Error:" in buffer.getvalue()
            assert os.listdir(directory) == [filename]
            with open(path, encoding="utf-8") as file:
                assert file.read() == "existing"
    with TemporaryDirectory() as directory:
        path = os.path.join(directory, "tournament-summary.json")
        os.symlink("missing-target", path)
        buffer = StringIO()
        with patch("builtins.input", side_effect=answers), redirect_stdout(buffer):
            main.run_application(directory)
        assert "Error:" in buffer.getvalue()
        assert os.listdir(directory) == ["tournament-summary.json"]
        assert os.path.islink(path)


def test_write_failure_leaves_no_exports():
    answers = [
        "2", "A", "Alpha", "B", "Beta", "league", "1", "7", "random",
        "4", "", "", "0", "", "", "1", "Court", "0",
    ]
    with TemporaryDirectory() as directory:
        buffer = StringIO()
        with patch("builtins.input", side_effect=answers), redirect_stdout(buffer), \
                patch("file_handler.export_schedule_csv", side_effect=OSError("write failed")):
            main.run_application(directory)
        assert "write failed" in buffer.getvalue()
        assert os.listdir(directory) == []


def test_individual_write_failure_leaves_no_partial_file():
    real_fdopen = os.fdopen

    @contextmanager
    def fail_during_write(descriptor, *args, **kwargs):
        with real_fdopen(descriptor, *args, **kwargs) as file:
            file.write("partial")
            raise OSError("write failed")
            yield file

    with TemporaryDirectory() as directory:
        with patch("file_handler.os.fdopen", side_effect=fail_during_write):
            expect_exception(
                OSError, file_handler.export_tournament_summary, None, {}, directory
            )
        assert os.listdir(directory) == []


def test_late_collision_rolls_back_without_overwriting():
    answers = [
        "2", "A", "Alpha", "B", "Beta", "league", "1", "7", "random",
        "4", "", "", "0", "", "", "1", "Court", "0",
    ]
    real_publish = file_handler._publish_file
    with TemporaryDirectory() as directory:
        collision = os.path.join(directory, "match-schedule.csv")

        def publish_with_race(source, destination):
            if destination == collision:
                with open(destination, "x", encoding="utf-8") as file:
                    file.write("other writer")
            return real_publish(source, destination)

        buffer = StringIO()
        with patch("builtins.input", side_effect=answers), redirect_stdout(buffer), \
                patch("file_handler._publish_file", side_effect=publish_with_race):
            main.run_application(directory)
        assert "Error:" in buffer.getvalue()
        assert os.listdir(directory) == ["match-schedule.csv"]
        with open(collision, encoding="utf-8") as file:
            assert file.read() == "other writer"


def test_partial_publication_failure_rolls_back_and_cleans_up():
    answers = [
        "2", "A", "Alpha", "B", "Beta", "league", "1", "7", "random",
        "4", "", "", "0", "", "", "1", "Court", "0",
    ]
    real_publish = file_handler._publish_file
    with TemporaryDirectory() as directory:
        failing_destination = os.path.join(directory, "match-schedule.csv")

        def partial_copy(source, destination):
            destination.write(b"partial")
            raise OSError("copy failed")

        def publish_with_failure(source, destination):
            if destination == failing_destination:
                with patch("file_handler.shutil.copyfileobj", side_effect=partial_copy):
                    return real_publish(source, destination)
            return real_publish(source, destination)

        buffer = StringIO()
        with patch("builtins.input", side_effect=answers), redirect_stdout(buffer), \
                patch("file_handler._publish_file", side_effect=publish_with_failure):
            main.run_application(directory)
        assert "copy failed" in buffer.getvalue()
        assert os.listdir(directory) == []


def test_rollback_preserves_a_replaced_output():
    answers = [
        "2", "A", "Alpha", "B", "Beta", "league", "1", "7", "random",
        "4", "", "", "0", "", "", "1", "Court", "0",
    ]
    real_publish = file_handler._publish_file
    with TemporaryDirectory() as directory:
        first = os.path.join(directory, "match-results.json")
        second = os.path.join(directory, "match-schedule.csv")

        def publish_with_replacement(source, destination):
            if destination == second:
                os.unlink(first)
                with open(first, "x", encoding="utf-8") as file:
                    file.write("replacement")
                raise OSError("publish failed")
            return real_publish(source, destination)

        buffer = StringIO()
        with patch("builtins.input", side_effect=answers), redirect_stdout(buffer), \
                patch("file_handler._publish_file", side_effect=publish_with_replacement):
            main.run_application(directory)
        assert "publish failed" in buffer.getvalue()
        assert os.listdir(directory) == ["match-results.json"]
        with open(first, encoding="utf-8") as file:
            assert file.read() == "replacement"


def test_knockout_bracket_collision_aborts_exports():
    data = {
        "participants": [{"participant_id": f"P{i}", "name": f"Team {i}"} for i in range(1, 5)],
        "venue_details": [{"name": "Court", "available_slots": list(range(20))}],
        "config": {
            "format": "knockout", "group_count": 2, "random_seed": 13,
            "result_mode": "random", "horizon_slots": 20, "minimum_rest_minutes": 0,
        },
    }
    with TemporaryDirectory() as directory:
        path = os.path.join(directory, "elimination-stages.json")
        with open(path, "w", encoding="utf-8") as file:
            file.write("existing")
        buffer = StringIO()
        with patch("input_handler.collect_tournament_input", return_value=data), redirect_stdout(buffer):
            main.run_application(directory)
        assert "Error:" in buffer.getvalue()
        assert os.listdir(directory) == ["elimination-stages.json"]
        with open(path, encoding="utf-8") as file:
            assert file.read() == "existing"


def test_real_knockout_and_partial_group_application():
    entrants = [
        {"participant_id": f"P{i}", "name": f"Team {i}"} for i in range(1, 5)
    ]
    for format_name, horizon in (("knockout", 20), ("group_to_knockout", 20),
                                 ("group_to_knockout", 1)):
        data = {
            "participants": entrants,
            "venue_details": [{"name": "Court", "available_slots": list(range(horizon))}],
            "config": {
                "format": format_name, "group_count": 2, "random_seed": 13,
                "result_mode": "random", "horizon_slots": horizon,
                "minimum_rest_minutes": 0,
            },
        }
        with TemporaryDirectory() as directory:
            buffer = StringIO()
            with patch("input_handler.collect_tournament_input", return_value=data), redirect_stdout(buffer):
                main.run_application(directory)
            text = buffer.getvalue()
            assert "Participants" in text and "P1: Team 1" in text
            assert "Fixtures and schedule" in text and "M001:" in text
            assert "Match results" in text and "Tournament summary" in text
            if format_name == "group_to_knockout":
                assert "Groups" in text and "G001" in text and "Standings" in text
            with open(os.path.join(directory, "tournament-summary.json"), encoding="utf-8") as file:
                summary = json.load(file)
            with open(os.path.join(directory, "match-schedule.csv"), encoding="utf-8", newline="") as file:
                schedule = list(csv.DictReader(file))
            if horizon == 1:
                assert "tournament is incomplete" in buffer.getvalue()
                assert summary["champion_id"] is None
                assert any(row["status"] == "unscheduled" for row in schedule)
                assert not os.path.exists(os.path.join(directory, "elimination-stages.json"))
            else:
                assert summary["champion_id"] in [item["participant_id"] for item in entrants]
                assert all(row["status"] == "scheduled" for row in schedule)
                with open(os.path.join(directory, "elimination-stages.json"), encoding="utf-8") as file:
                    bracket = json.load(file)
                assert bracket["champion_id"] == summary["champion_id"]
                assert "Knockout bracket" in text and "Round 1" in text
                assert f'Champion: {summary["champion_id"]}' in text


if __name__ == "__main__":
    tests = [
        test_json_loading_and_invalid_inputs,
        test_exports_contents_headers_and_overwrite_protection,
        test_invalid_exports_leave_no_file,
        test_default_output_directory,
        test_real_application_and_existing_outputs,
        test_preexisting_destination_aborts_entire_export,
        test_write_failure_leaves_no_exports,
        test_individual_write_failure_leaves_no_partial_file,
        test_late_collision_rolls_back_without_overwriting,
        test_partial_publication_failure_rolls_back_and_cleans_up,
        test_rollback_preserves_a_replaced_output,
        test_knockout_bracket_collision_aborts_exports,
        test_real_knockout_and_partial_group_application,
    ]
    for test in tests:
        test()
    print(f"{len(tests)} file-handler checks passed.")

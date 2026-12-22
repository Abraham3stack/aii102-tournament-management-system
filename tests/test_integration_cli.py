"""Exercise the actual terminal entry point and exported tournament data."""

import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]


def _answers(format_name, count=8, horizon=100, mode="random", group_count=2):
    answers = [str(count)]
    for number in range(1, count + 1):
        answers.extend([f"P{number:03d}", f"Team {number}"])
    answers.extend([
        format_name, str(group_count), "13", mode, str(horizon), "", "", "60", "", "", "2",
    ])
    slots = ",".join(str(slot) for slot in range(horizon))
    for number in (1, 2):
        answers.extend([f"Court {number}", slots])
    return answers


def _run_cli(directory, answers):
    return subprocess.run(
        [sys.executable, "-B", str(ROOT / "main.py")],
        input="\n".join(answers) + "\n", text=True, capture_output=True,
        cwd=directory, timeout=120, check=True,
    ).stdout


def _read_outputs(directory):
    output = Path(directory) / "outputs"
    data = {}
    for path in output.iterdir():
        if path.suffix == ".json":
            data[path.name] = json.loads(path.read_text(encoding="utf-8"))
        elif path.suffix == ".csv":
            with path.open(encoding="utf-8", newline="") as stream:
                reader = csv.DictReader(stream)
                data[path.name] = (reader.fieldnames, list(reader))
        else:
            raise AssertionError(f"Unexpected output: {path.name}")
    return data


def test_complete_terminal_lifecycles_and_exported_schedules():
    cases = [
        ("league", 8, 2, 28), ("group_to_knockout", 8, 2, 15),
        ("group_to_knockout", 6, 3, 8), ("knockout", 8, 2, 7),
        ("knockout", 5, 2, 4),
    ]
    for format_name, count, group_count, expected in cases:
        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / "outputs").mkdir()
            text = _run_cli(directory, _answers(format_name, count, group_count=group_count))
            data = _read_outputs(directory)
            assert "Error:" not in text
            assert "Participants" in text and "Fixtures and schedule" in text
            assert "Match results" in text and "Tournament summary" in text
            schedule_header, rows = data["match-schedule.csv"]
            assert schedule_header == [
                "match_id", "participant_a", "participant_b", "stage",
                "group_id", "venue_id", "slot", "status",
            ]
            outcomes = data["match-results.json"]
            summary = data["tournament-summary.json"]
            assert len(rows) == len(outcomes) == expected
            assert summary["champion_id"] in {f"P{n:03d}" for n in range(1, count + 1)}
            assert summary["metrics"]["completed_match_count"] == expected
            assert {row["match_id"] for row in rows} == set(outcomes)
            assert all(row["status"] == "scheduled" for row in rows)
            for index, row in enumerate(rows):
                result = outcomes[row["match_id"]]
                assert set(result["scores"]) == {row["participant_a"], row["participant_b"]}
                for other in rows[index + 1:]:
                    slot, other_slot = int(row["slot"]), int(other["slot"])
                    if row["venue_id"] == other["venue_id"]:
                        assert slot != other_slot
                    if {row["participant_a"], row["participant_b"]} & {
                        other["participant_a"], other["participant_b"]
                    }:
                        assert abs(slot - other_slot) >= 2
            if format_name == "league":
                header, standings = data["final-standings.csv"]
                assert header == [
                    "participant_id", "played", "wins", "draws", "losses",
                    "scores_for", "scores_against", "score_difference", "points", "rank",
                ]
                assert len(standings) == count
                assert standings[0]["participant_id"] == summary["champion_id"]
                assert len({frozenset((r["participant_a"], r["participant_b"])) for r in rows}) == expected
            else:
                bracket = data["elimination-stages.json"]
                assert bracket["champion_id"] == summary["champion_id"]
                if count == 5:
                    assert len(bracket["rounds"][0]["bye_advances"]) == 3
                if format_name == "group_to_knockout":
                    assert "Groups" in text and "Standings" in text
                    assert sum(row["stage"] == "group" for row in rows) == (12 if count == 8 else 3)
                    assert len(bracket["rounds"][0]["matches"]) == group_count
                    if group_count == 3:
                        assert sum(len(round_["bye_advances"]) for round_ in bracket["rounds"]) == 1
                    for match in bracket["rounds"][0]["matches"]:
                        first, second = match["participant_ids"]
                        assert bracket["participant_group_ids"][first] != bracket["participant_group_ids"][second]


def test_terminal_partial_schedule_and_export_collision():
    with tempfile.TemporaryDirectory() as directory:
        output = Path(directory) / "outputs"
        output.mkdir()
        text = _run_cli(directory, _answers("group_to_knockout", horizon=1))
        data = _read_outputs(directory)
        _, rows = data["match-schedule.csv"]
        outcomes = data["match-results.json"]
        assert "tournament is incomplete" in text
        assert any(row["status"] == "unscheduled" for row in rows)
        assert set(outcomes) == {row["match_id"] for row in rows if row["status"] == "scheduled"}
        assert data["tournament-summary.json"]["champion_id"] is None
        assert "elimination-stages.json" not in data
        before = {path.name: path.read_bytes() for path in output.iterdir()}
        text = _run_cli(directory, _answers("group_to_knockout", horizon=1))
        assert "Error:" in text and "File exists" in text
        assert {path.name: path.read_bytes() for path in output.iterdir()} == before


def test_terminal_invalid_input_retry_and_manual_tie_break():
    with tempfile.TemporaryDirectory() as directory:
        (Path(directory) / "outputs").mkdir()
        answers = [
            "1", "2", "A", "Alpha", "A", "Beta", "B", "Beta",
            "knockout", "1", "7", "manual", "4", "", "", "0", "", "",
            "1", "Court", "0,0", "0", "-1", "1", "1", "invalid", "A",
        ]
        text = _run_cli(directory, answers)
        data = _read_outputs(directory)
        assert "at least 2" in text and "must not be repeated" in text
        assert "Winner must be one" in text
        result = next(iter(data["match-results.json"].values()))
        assert result["tie_break_method"] == "manual_selection"
        assert result["winner_id"] == "A"
        assert data["tournament-summary.json"]["champion_id"] == "A"

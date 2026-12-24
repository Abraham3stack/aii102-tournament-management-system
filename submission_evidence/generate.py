"""Generate reproducible tournament inputs, comparisons, and example exports."""

import csv
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import experiments
import file_handler
import main


def _write_json(path, data):
    with path.open("x", encoding="utf-8") as output:
        json.dump(data, output, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        output.write("\n")


def _sample_input(count):
    horizon = 600
    return {
        "participants": [
            {"participant_id": f"P{number:03d}", "name": f"Team {number}"}
            for number in range(1, count + 1)
        ],
        "venue_details": [
            {"name": f"Court {number}", "available_slots": list(range(horizon))}
            for number in (1, 2)
        ],
        "config": {
            "format": "league",
            "group_count": 2,
            "random_seed": 13,
            "result_mode": "random",
            "horizon_slots": horizon,
            "slot_duration_minutes": 60,
            "match_duration_minutes": 60,
            "minimum_rest_minutes": 60,
            "random_score_min": 0,
            "random_score_max": 5,
        },
    }


def _terminal_answers(data, format_name):
    answers = [str(len(data["participants"]))]
    for participant in data["participants"]:
        answers.extend([participant["participant_id"], participant["name"]])
    config = data["config"]
    answers.extend([
        format_name, str(config["group_count"]), str(config["random_seed"]),
        config["result_mode"], str(config["horizon_slots"]),
        str(config["slot_duration_minutes"]), str(config["match_duration_minutes"]),
        str(config["minimum_rest_minutes"]), str(config["random_score_min"]),
        str(config["random_score_max"]), str(len(data["venue_details"])),
    ])
    for venue in data["venue_details"]:
        answers.extend([venue["name"], ",".join(map(str, venue["available_slots"]))])
    return "\n".join(answers) + "\n"


def _write_comparison_csvs(output, comparisons):
    fields = [
        "participant_count", "format", "status", "completed_match_count",
        "tournament_duration_minutes", "mean_rest_minutes", "minimum_rest_minutes",
        "venue_utilization_percent",
    ]
    with (output / "comparison.csv").open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for record in comparisons:
            row = {field: record[field] for field in fields[:3]}
            row.update({field: record["metrics"][field] for field in fields[3:]})
            writer.writerow(row)
    with (output / "matches-per-participant.csv").open(
        "x", encoding="utf-8", newline=""
    ) as stream:
        writer = csv.writer(stream)
        writer.writerow(["participant_count", "format", "participant_id", "matches_played"])
        for record in comparisons:
            for participant_id, count in record["metrics"]["matches_played_per_participant"].items():
                writer.writerow([record["participant_count"], record["format"], participant_id, count])


def _retain_application_exports(output, data, comparison):
    format_name = comparison["format"]
    with tempfile.TemporaryDirectory() as working:
        working_path = Path(working)
        source = working_path / "outputs"
        source.mkdir()
        process = subprocess.run(
            [sys.executable, "-B", str(ROOT / "main.py")],
            input=_terminal_answers(data, format_name), text=True, capture_output=True,
            cwd=working, timeout=120, check=True,
        )
        if "Error:" in process.stdout:
            raise RuntimeError(f"The {format_name} application run reported an error.")
        expected = {"match-results.json", "match-schedule.csv", "tournament-summary.json"}
        expected.add("final-standings.csv" if format_name == "league" else "elimination-stages.json")
        if {path.name for path in source.iterdir()} != expected:
            raise ValueError(f"Unexpected {format_name} export files.")
        with (source / "tournament-summary.json").open(encoding="utf-8") as stream:
            summary = json.load(stream)
        if summary["metrics"] != comparison["metrics"] or not summary["champion_id"]:
            raise ValueError(f"The {format_name} application metrics do not match the comparison.")
        with (source / "match-results.json").open(encoding="utf-8") as stream:
            results = json.load(stream)
        with (source / "match-schedule.csv").open(encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        if (len(rows) != comparison["metrics"]["completed_match_count"]
                or set(results) != {row["match_id"] for row in rows}
                or any(row["status"] != "scheduled" for row in rows)):
            raise ValueError(f"The {format_name} results and schedule disagree.")
        destination = output / f"8-{format_name}"
        destination.mkdir()
        for path in sorted(source.iterdir()):
            shutil.copyfile(path, destination / path.name)


def generate(output):
    """Create all evidence in a new directory, without changing application files."""
    output.mkdir()
    inputs = output / "inputs"
    inputs.mkdir()
    datasets = {}
    for count in (8, 16, 32):
        path = inputs / f"participants-{count}.json"
        _write_json(path, _sample_input(count))
        datasets[count] = file_handler.load_tournament_input(str(path))

    reference = datasets[8]
    for count in (16, 32):
        if (datasets[count]["config"] != reference["config"]
                or datasets[count]["venue_details"] != reference["venue_details"]):
            raise ValueError("Experiment conditions must be identical across datasets.")
    participant_sets = {count: data["participants"] for count, data in datasets.items()}
    venues = main.assign_venue_ids(reference["venue_details"])
    comparisons = experiments.compare_formats(participant_sets, venues, reference["config"])
    _write_json(output / "comparison.json", comparisons)
    _write_comparison_csvs(output, comparisons)
    for comparison in comparisons:
        if comparison["participant_count"] == 8:
            _retain_application_exports(output, reference, comparison)
    print(f"Generated {len(comparisons)} comparisons and three sets of application exports.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python3 -B submission_evidence/generate.py NEW_OUTPUT_DIRECTORY")
    generate(Path(sys.argv[1]))

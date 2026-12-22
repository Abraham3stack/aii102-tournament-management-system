
"""Read input data and write required exports without calculating results."""

import json
import csv
import os


def load_tournament_input(path):
    """Load tournament input from a JSON file."""
    with open(path, "r", encoding="utf-8") as file:
        data = json.load(file)

    return data


def export_match_results(
    matches, results_by_match, output_directory="outputs"
):
    """Export match results as JSON."""
    os.makedirs(output_directory, exist_ok=True)

    data = {
        "matches": matches,
        "results": results_by_match
    }

    path = os.path.join(output_directory, "match_results.json")

    with open(path, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=4)


def export_standings_csv(standings, output_directory="outputs"):
    """Export standings as CSV."""
    os.makedirs(output_directory, exist_ok=True)

    path = os.path.join(output_directory, "standings.csv")

    with open(path, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)

        if standings:
            writer.writerow(standings[0].keys())

            for team in standings:
                writer.writerow(team.values())


def export_schedule_csv(schedule, matches, output_directory="outputs"):
    """Export schedule data as CSV."""
    os.makedirs(output_directory, exist_ok=True)

    path = os.path.join(output_directory, "schedule.csv")

    with open(path, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)

        writer.writerow(["Match", "Schedule"])

        for i in range(len(matches)):
            writer.writerow([matches[i], schedule[i]])


def export_elimination_stages(bracket, output_directory="outputs"):
    """Export knockout stages as JSON."""
    os.makedirs(output_directory, exist_ok=True)

    path = os.path.join(output_directory, "elimination_stages.json")

    with open(path, "w", encoding="utf-8") as file:
        json.dump(bracket, file, indent=4)


def export_tournament_summary(
    champion_id, metrics, output_directory="outputs"
):
    """Export tournament summary as JSON."""
    os.makedirs(output_directory, exist_ok=True)

    data = {
        "champion_id": champion_id,
        "metrics": metrics
    }

    path = os.path.join(output_directory, "tournament_summary.json")

    with open(path, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=4)

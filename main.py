"""Application entry point and high-level coordination; no tournament rules."""

import random

import display
import file_handler
import groups
import input_handler
import knockout
import metrics
import participants
import rankings
import results
import scheduling
import tournament_formats


def assign_venue_ids(venue_details):
    """Return canonical venue records with IDs in input order."""
    if not isinstance(venue_details, list):
        raise ValueError("Venue details must be a list.")
    venues = []
    for number, detail in enumerate(venue_details, 1):
        if not isinstance(detail, dict):
            raise ValueError("Each venue must be a dictionary.")
        name = detail.get("name")
        slots = detail.get("available_slots")
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Each venue must have a non-empty name.")
        if not isinstance(slots, list):
            raise ValueError("Venue availability must be a list of slots.")
        seen_slots = []
        for slot in slots:
            if type(slot) is not int or slot < 0 or slot in seen_slots:
                raise ValueError("Venue availability must contain unique non-negative slots.")
            seen_slots.append(slot)
        venues.append({
            "venue_id": f"V{number:03d}",
            "name": name,
            "available_slots": list(slots),
        })
    return venues


def _collect_results(matches, schedule, config, rng, results_by_match, next_number):
    assigned_ids = [item["match_id"] for item in schedule["assignments"]]
    ready = [
        match for match in matches
        if match["match_id"] in assigned_ids and match["match_id"] not in results_by_match
    ]
    if not ready:
        return next_number
    if config["result_mode"] == "random":
        generated = results.generate_random_results(ready, config, rng, next_number)
    else:
        generated = {}
        for match in ready:
            score_a, score_b = input_handler.collect_manual_scores(match)
            result = results.create_result(match, score_a, score_b, next_number)
            generated[match["match_id"]] = result
            next_number += 1

    if not isinstance(generated, dict) or set(generated) != {
        match["match_id"] for match in ready
    }:
        raise ValueError("Result generation must return one result for every scheduled match.")
    if config["result_mode"] == "random":
        next_number += len(generated)
    for match in ready:
        match_id = match["match_id"]
        result = generated[match_id]
        if not isinstance(result, dict) or result.get("match_id") != match_id:
            raise ValueError("A result must reference its scheduled match.")
        if match["stage"] == "knockout" and result["winner_id"] is None:
            if config["result_mode"] == "manual":
                winner_id = input_handler.collect_manual_knockout_winner(match)
                result = knockout.resolve_manual_draw(result, winner_id)
            else:
                result = knockout.resolve_random_draw(result, rng)
        results_by_match[match_id] = result
    return next_number


def _group_standings(allocated_groups, matches, results_by_match):
    standings = []
    for group in allocated_groups:
        completed = [
            match for match in matches
            if match["group_id"] == group["group_id"]
            and match["match_id"] in results_by_match
        ]
        group_results = {
            match["match_id"]: results_by_match[match["match_id"]]
            for match in completed
        }
        rows = rankings.calculate_standings(
            group["participant_ids"], completed, group_results
        )
        standings.append({"group_id": group["group_id"], "standings": rows})
    return standings


def _run_application(output_directory):
    tournament_input = input_handler.collect_tournament_input()
    if not isinstance(tournament_input, dict) or any(
        key not in tournament_input for key in ("participants", "venue_details", "config")
    ):
        raise ValueError("Tournament input must include participants, venues, and configuration.")
    participant_records = tournament_input["participants"]
    participants.validate_participants(participant_records)
    venues = assign_venue_ids(tournament_input["venue_details"])
    config = tournament_formats.validate_tournament_config(
        tournament_input["config"], participant_records, venues
    )

    allocated_groups = None
    if config["format"] == "group_to_knockout":
        allocated_groups = groups.allocate_groups(
            participant_records, config["group_count"], config["random_seed"]
        )
        groups.validate_group_to_knockout(allocated_groups)
        display.show_groups(allocated_groups, participant_records)

    tournament = tournament_formats.build_tournament(
        participant_records, config, allocated_groups
    )
    all_matches = list(tournament["matches"])
    current_matches = tournament["matches"]
    bracket = tournament["bracket"]
    next_match_number = tournament["next_match_number"]
    schedule = {"assignments": [], "unscheduled_match_ids": [], "deferred_match_ids": []}
    results_by_match = {}
    next_result_number = 1
    rng = random.Random(config["random_seed"])
    group_standings = []

    while True:
        schedule = scheduling.schedule_matches(
            all_matches, venues, config, list(results_by_match), schedule
        )
        next_result_number = _collect_results(
            current_matches, schedule, config, rng, results_by_match, next_result_number
        )
        if any(match["match_id"] not in results_by_match for match in current_matches):
            break
        if config["format"] == "league":
            break
        if config["format"] == "group_to_knockout" and bracket is None:
            group_standings = _group_standings(allocated_groups, all_matches, results_by_match)
            prepared = tournament_formats.prepare_group_knockout_stage(
                group_standings, [match["match_id"] for match in current_matches],
                next_match_number,
            )
        else:
            prepared = knockout.advance_bracket(bracket, results_by_match, next_match_number)
        bracket = prepared["bracket"]
        current_matches = prepared["ready_matches"]
        next_match_number = prepared["next_match_number"]
        if bracket["champion_id"] is not None:
            break
        all_matches.extend(current_matches)

    if schedule["unscheduled_match_ids"] or schedule["deferred_match_ids"]:
        display.show_error(
            "Some matches could not be scheduled or are deferred; "
            "the tournament is incomplete."
        )
    display.show_fixtures(all_matches, schedule)

    standings = []
    if config["format"] == "league":
        completed = [match for match in all_matches if match["match_id"] in results_by_match]
        standings = rankings.calculate_standings(
            [participant["participant_id"] for participant in participant_records],
            completed, results_by_match,
        )
        display.show_standings(standings)
    elif config["format"] == "group_to_knockout":
        if not group_standings:
            group_standings = _group_standings(allocated_groups, all_matches, results_by_match)
        for group in group_standings:
            display.show_standings(group["standings"])
    if bracket is not None:
        display.show_bracket(bracket)

    champion_id = rankings.determine_champion(
        config["format"], standings, bracket, all_matches, results_by_match
    )
    metric_values = metrics.calculate_metrics(
        participant_records, all_matches, results_by_match, schedule, venues, config
    )
    file_handler.export_match_results(all_matches, results_by_match, output_directory)
    file_handler.export_schedule_csv(schedule, all_matches, output_directory)
    if config["format"] == "league":
        file_handler.export_standings_csv(standings, output_directory)
    if bracket is not None:
        file_handler.export_elimination_stages(bracket, output_directory)
    file_handler.export_tournament_summary(champion_id, metric_values, output_directory)


def run_application(output_directory="outputs"):
    """Collect input and coordinate one tournament run."""
    try:
        _run_application(output_directory)
    except EOFError:
        display.show_error("Input ended before the tournament was complete.")
    except (ValueError, OSError) as error:
        display.show_error(str(error))


def main():
    """Run the terminal application."""
    run_application()


if __name__ == "__main__":
    main()

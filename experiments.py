"""Coordinate reproducible comparisons of tournament formats."""

import random
from copy import deepcopy

import groups
import knockout
import metrics
import participants
import rankings
import results
import scheduling
import tournament_formats


def _run_format(participant_records, venues, config):
    allocated_groups = None
    if config["format"] == "group_to_knockout":
        allocated_groups = groups.allocate_groups(
            participant_records, config["group_count"], config["random_seed"]
        )
        groups.validate_group_to_knockout(allocated_groups)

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

    while True:
        schedule = scheduling.schedule_matches(
            all_matches, venues, config, list(results_by_match), schedule
        )
        assigned_ids = [assignment["match_id"] for assignment in schedule["assignments"]]
        ready = [
            match for match in current_matches
            if match["match_id"] in assigned_ids and match["match_id"] not in results_by_match
        ]
        if ready:
            generated = results.generate_random_results(
                ready, config, rng, next_result_number
            )
            if not isinstance(generated, dict) or set(generated) != {
                match["match_id"] for match in ready
            }:
                raise ValueError("Result generation must return one result per scheduled match.")
            for match in ready:
                match_id = match["match_id"]
                result = generated[match_id]
                if not isinstance(result, dict) or result.get("match_id") != match_id:
                    raise ValueError("A result must reference its scheduled match.")
                if match["stage"] == "knockout" and result["winner_id"] is None:
                    result = knockout.resolve_random_draw(result, rng)
                results_by_match[match_id] = result
            next_result_number += len(ready)

        if any(match["match_id"] not in results_by_match for match in current_matches):
            status = "partial"
            break
        if config["format"] == "league":
            status = "complete"
            break
        if config["format"] == "group_to_knockout" and bracket is None:
            group_standings = []
            for group in allocated_groups:
                group_matches = [
                    match for match in current_matches
                    if match["group_id"] == group["group_id"]
                ]
                group_results = {
                    match["match_id"]: results_by_match[match["match_id"]]
                    for match in group_matches
                }
                group_standings.append({
                    "group_id": group["group_id"],
                    "standings": rankings.calculate_standings(
                        group["participant_ids"], group_matches, group_results
                    ),
                })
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
            status = "complete"
            break
        all_matches.extend(current_matches)

    metric_values = metrics.calculate_metrics(
        participant_records, all_matches, results_by_match, schedule, venues, config
    )
    return {
        "participant_count": len(participant_records),
        "format": config["format"],
        "participants": deepcopy(participant_records),
        "venues": deepcopy(venues),
        "config": deepcopy(config),
        "schedule": schedule,
        "metrics": metric_values,
        "status": status,
    }


def compare_formats(participant_sets, venues, base_config):
    """Compare all three formats for each required participant count."""
    counts = (8, 16, 32)
    if not isinstance(participant_sets, dict) or set(participant_sets) != set(counts):
        raise ValueError("Participant sets must contain exactly the counts 8, 16, and 32.")
    for count in counts:
        records = participant_sets[count]
        if not isinstance(records, list) or len(records) != count:
            raise ValueError(f"The participant set for {count} must contain {count} records.")
    if not isinstance(base_config, dict) or base_config.get("result_mode") != "random":
        raise ValueError("Experiments require a configuration with random result mode.")

    formats = ("league", "knockout", "group_to_knockout")
    configs = {}
    for count in counts:
        records = participant_sets[count]
        participants.validate_participants(records)
        for format_name in formats:
            config = dict(base_config, format=format_name, group_count=2)
            configs[(count, format_name)] = tournament_formats.validate_tournament_config(
                config, records, venues
            )

    comparisons = []
    for count in counts:
        for format_name in formats:
            comparisons.append(_run_format(
                participant_sets[count], venues, configs[(count, format_name)]
            ))
    return comparisons

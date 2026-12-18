"""Coordinate tournament formats without duplicating their core responsibilities."""

import random

import fixtures
import groups as group_allocation
import knockout
import rankings


def _participant_ids(participants):
    if not isinstance(participants, list) or len(participants) < 2:
        raise ValueError("At least two participants are required.")
    ids = []
    for participant in participants:
        if not isinstance(participant, dict):
            raise ValueError("Each participant must be a dictionary.")
        participant_id = participant.get("participant_id")
        if not isinstance(participant_id, str) or not participant_id.strip():
            raise ValueError("Each participant must have a non-empty ID.")
        if participant_id in ids:
            raise ValueError("Participant IDs must be unique.")
        ids.append(participant_id)
    return ids


def _validate_match_number(first_match_number):
    if type(first_match_number) is not int or first_match_number < 1:
        raise ValueError("The first match number must be a positive integer.")


def _validate_configuration(config, participant_count):
    if not isinstance(config, dict):
        raise ValueError("Tournament configuration must be a dictionary.")
    checked = dict(config)
    checked.setdefault("random_score_min", 0)
    checked.setdefault("random_score_max", 5)
    checked.setdefault("slot_duration_minutes", 60)
    checked.setdefault("match_duration_minutes", 60)
    if checked.get("format") not in ("league", "knockout", "group_to_knockout"):
        raise ValueError("Choose a valid tournament format.")
    if checked.get("result_mode") not in ("manual", "random"):
        raise ValueError("Choose manual or random result mode.")
    if type(checked.get("random_seed")) is not int:
        raise ValueError("The random seed must be an integer.")
    for key in ("group_count", "horizon_slots", "slot_duration_minutes", "match_duration_minutes"):
        if type(checked.get(key)) is not int or checked[key] < 1:
            raise ValueError(f"{key} must be a positive integer.")
    for key in ("minimum_rest_minutes", "random_score_min", "random_score_max"):
        if type(checked.get(key)) is not int or checked[key] < 0:
            raise ValueError(f"{key} must be a non-negative integer.")
    if checked["random_score_min"] > checked["random_score_max"]:
        raise ValueError("The minimum score cannot exceed the maximum score.")
    if checked["format"] == "group_to_knockout":
        if checked["group_count"] < 2 or participant_count < 2 * checked["group_count"]:
            raise ValueError("Group knockout needs at least two groups with two participants each.")
    return checked


def validate_tournament_config(config, participants, venues):
    """Return a validated copy of the configuration with defaults applied."""
    participant_ids = _participant_ids(participants)
    checked = _validate_configuration(config, len(participant_ids))

    if not isinstance(venues, list):
        raise ValueError("Venues must be a list.")
    venue_ids = []
    for venue in venues:
        if not isinstance(venue, dict):
            raise ValueError("Each venue must be a dictionary.")
        venue_id = venue.get("venue_id")
        if not isinstance(venue_id, str) or not venue_id.strip() or venue_id in venue_ids:
            raise ValueError("Venue IDs must be non-empty and unique.")
        venue_ids.append(venue_id)
        slots = venue.get("available_slots")
        if not isinstance(slots, list):
            raise ValueError("Venue availability must be a list of slots.")
        seen_slots = []
        for slot in slots:
            if type(slot) is not int or slot < 0 or slot >= checked["horizon_slots"]:
                raise ValueError("Venue availability contains an invalid slot.")
            if slot in seen_slots:
                raise ValueError("Venue availability contains duplicate slots.")
            seen_slots.append(slot)
    return checked


def build_tournament(
    participants, config, groups=None, first_match_number=1
):
    """Build the selected format's initially playable matches."""
    ids = _participant_ids(participants)
    _validate_match_number(first_match_number)
    config = _validate_configuration(config, len(ids))
    format_name = config.get("format")
    if format_name == "league":
        generated = fixtures.generate_round_robin_fixtures(ids, first_match_number)
        return {
            "format": format_name, "matches": generated["matches"], "bracket": None,
            "next_match_number": generated["next_match_number"],
        }
    if format_name == "knockout":
        shuffled = list(participants)
        random.Random(config["random_seed"]).shuffle(shuffled)
        qualifiers = [
            {"participant_id": participant["participant_id"], "group_id": None, "group_rank": None}
            for participant in shuffled
        ]
        created = knockout.create_bracket(qualifiers, format_name, first_match_number)
        return {
            "format": format_name, "matches": created["ready_matches"],
            "bracket": created["bracket"], "next_match_number": created["next_match_number"],
        }

    count = config.get("group_count")
    if type(count) is not int or count < 2:
        raise ValueError("Group knockout requires at least two groups.")
    if not isinstance(groups, list) or len(groups) != count:
        raise ValueError("The group count must match the supplied groups.")
    group_allocation.validate_group_to_knockout(groups)
    allocated_ids = []
    group_ids = []
    sizes = []
    for group in groups:
        if not isinstance(group, dict):
            raise ValueError("Each group must be a dictionary.")
        group_id = group.get("group_id")
        members = group.get("participant_ids")
        if not isinstance(group_id, str) or not group_id.strip() or group_id in group_ids:
            raise ValueError("Group IDs must be non-empty and unique.")
        if not isinstance(members, list) or len(members) < 2:
            raise ValueError("Each group must contain at least two participants.")
        group_ids.append(group_id)
        sizes.append(len(members))
        for member in members:
            if not isinstance(member, str) or member not in ids or member in allocated_ids:
                raise ValueError("Every participant must be allocated to exactly one group.")
            allocated_ids.append(member)
    if len(allocated_ids) != len(ids):
        raise ValueError("Every participant must be allocated to exactly one group.")
    if max(sizes) - min(sizes) > 1:
        raise ValueError("Group sizes must differ by no more than one.")
    matches = []
    next_number = first_match_number
    for group in groups:
        generated = fixtures.generate_round_robin_fixtures(
            group["participant_ids"], next_number, group["group_id"]
        )
        matches.extend(generated["matches"])
        next_number = generated["next_match_number"]
    return {
        "format": format_name, "matches": matches, "bracket": None,
        "next_match_number": next_number,
    }


def prepare_group_knockout_stage(
    group_standings, completed_group_match_ids, first_match_number
):
    """Select qualifiers from complete group standings and prepare their bracket."""
    _validate_match_number(first_match_number)
    if not isinstance(group_standings, list) or len(group_standings) < 2:
        raise ValueError("At least two group standings are required.")
    if not isinstance(completed_group_match_ids, list):
        raise ValueError("Completed group match IDs must be a list.")
    completed_ids = []
    for match_id in completed_group_match_ids:
        if not isinstance(match_id, str) or not match_id.strip() or match_id in completed_ids:
            raise ValueError("Completed group match IDs must be non-empty and unique.")
        completed_ids.append(match_id)

    group_ids = []
    participant_ids = []
    top_two = []
    expected_matches = 0
    for group in group_standings:
        if not isinstance(group, dict):
            raise ValueError("Each group standing must be a dictionary.")
        group_id = group.get("group_id")
        rows = group.get("standings")
        if not isinstance(group_id, str) or not group_id.strip() or group_id in group_ids:
            raise ValueError("Group IDs must be non-empty and unique.")
        if not isinstance(rows, list) or len(rows) < 2:
            raise ValueError("Each group needs at least two standings.")
        group_ids.append(group_id)
        expected_matches += len(rows) * (len(rows) - 1) // 2
        for row in rows:
            if not isinstance(row, dict):
                raise ValueError("Each standing must be a dictionary.")
            participant_id = row.get("participant_id")
            if (
                not isinstance(participant_id, str) or not participant_id.strip()
                or participant_id in participant_ids
            ):
                raise ValueError("Standing participant IDs must be non-empty and unique.")
            if type(row.get("played")) is not int or row["played"] != len(rows) - 1:
                raise ValueError("Every group match must be completed before qualification.")
            participant_ids.append(participant_id)
    if len(completed_ids) != expected_matches:
        raise ValueError("Every group match must be completed before qualification.")

    for group in group_standings:
        selected = rankings.select_top_two(group["standings"])
        if not isinstance(selected, list) or len(selected) != 2:
            raise ValueError("Each group must provide two qualifiers.")
        expected = [group["standings"][0]["participant_id"], group["standings"][1]["participant_id"]]
        if selected != expected:
            raise ValueError("Qualifiers must be the top two in group standings.")
        top_two.append(selected)

    qualifiers = []
    for index in range(len(group_standings)):
        next_index = (index + 1) % len(group_standings)
        qualifiers.append({
            "participant_id": top_two[index][0],
            "group_id": group_ids[index], "group_rank": 1,
        })
        qualifiers.append({
            "participant_id": top_two[next_index][1],
            "group_id": group_ids[next_index], "group_rank": 2,
        })
    return knockout.create_bracket(
        qualifiers, "group_to_knockout", first_match_number, completed_ids
    )

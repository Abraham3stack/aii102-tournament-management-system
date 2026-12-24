"""Schedule matches against venues, slots, availability, rest, and horizon constraints."""


def _is_id(value):
    return isinstance(value, str) and bool(value.strip())


def _validate_inputs(matches, venues, config, completed_match_ids, schedule):
    """Reject malformed data before attempting to place any matches."""
    if not isinstance(config, dict):
        raise ValueError("Tournament configuration must be a dictionary.")
    for key in ("horizon_slots", "slot_duration_minutes", "match_duration_minutes"):
        if type(config.get(key)) is not int or config[key] <= 0:
            raise ValueError(f"{key} must be a positive integer.")
    if type(config.get("minimum_rest_minutes")) is not int:
        raise ValueError("minimum_rest_minutes must be a non-negative integer.")
    if config["minimum_rest_minutes"] < 0:
        raise ValueError("minimum_rest_minutes must be a non-negative integer.")

    if not isinstance(matches, list):
        raise ValueError("Matches must be a list.")
    matches_by_id = {}
    for match in matches:
        if not isinstance(match, dict) or not _is_id(match.get("match_id")):
            raise ValueError("Each match must have a non-empty ID.")
        match_id = match["match_id"]
        if match_id in matches_by_id:
            raise ValueError("Match IDs must be unique.")
        participants = match.get("participant_ids")
        if not isinstance(participants, list) or len(participants) != 2:
            raise ValueError("Each match must have two participant slots.")
        for participant in participants:
            if participant is not None and not _is_id(participant):
                raise ValueError("Participant IDs must be non-empty strings or None.")
        if participants[0] is not None and participants[0] == participants[1]:
            raise ValueError("A participant cannot play against themselves.")
        dependencies = match.get("depends_on")
        if not isinstance(dependencies, list):
            raise ValueError("Match prerequisites must be a list.")
        seen_dependencies = []
        for dependency in dependencies:
            if not _is_id(dependency):
                raise ValueError("Prerequisite IDs must be non-empty strings.")
            if dependency in seen_dependencies or dependency == match_id:
                raise ValueError("Match prerequisites must be unique and not self-referential.")
            seen_dependencies.append(dependency)
        matches_by_id[match_id] = match

    if not isinstance(venues, list):
        raise ValueError("Venues must be a list.")
    venues_by_id = {}
    for venue in venues:
        if not isinstance(venue, dict) or not _is_id(venue.get("venue_id")):
            raise ValueError("Each venue must have a non-empty ID.")
        venue_id = venue["venue_id"]
        if venue_id in venues_by_id or not _is_id(venue.get("name")):
            raise ValueError("Venue IDs must be unique and names must be non-empty.")
        slots = venue.get("available_slots")
        if not isinstance(slots, list):
            raise ValueError("Venue availability must be a list of slots.")
        seen_slots = []
        for slot in slots:
            if type(slot) is not int or slot < 0 or slot >= config["horizon_slots"]:
                raise ValueError("Venue availability contains an invalid slot.")
            if slot in seen_slots:
                raise ValueError("Venue availability contains duplicate slots.")
            seen_slots.append(slot)
        venues_by_id[venue_id] = venue

    if not isinstance(completed_match_ids, list):
        raise ValueError("Completed match IDs must be a list.")
    seen_completed_ids = []
    for match_id in completed_match_ids:
        if not _is_id(match_id) or match_id in seen_completed_ids:
            raise ValueError("Completed match IDs must be valid and unique.")
        seen_completed_ids.append(match_id)

    if not isinstance(schedule, dict):
        raise ValueError("Existing schedule must be a dictionary.")
    for key in ("assignments", "unscheduled_match_ids", "deferred_match_ids"):
        if not isinstance(schedule.get(key), list):
            raise ValueError(f"Schedule {key} must be a list.")
    return matches_by_id, venues_by_id


def _fits(match, venue, slot, assignments, matches_by_id, config):
    """Check availability, venue conflicts, participant conflicts, and rest."""
    slot_length = config["slot_duration_minutes"]
    start = slot * slot_length
    end = start + config["match_duration_minutes"]
    if end > config["horizon_slots"] * slot_length:
        return False
    last_occupied_slot = (end - 1) // slot_length
    for occupied_slot in range(slot, last_occupied_slot + 1):
        if occupied_slot not in venue["available_slots"]:
            return False

    for assignment in assignments:
        other_start = assignment["slot"] * slot_length
        other_end = other_start + config["match_duration_minutes"]
        if assignment["venue_id"] == venue["venue_id"]:
            if start < other_end and other_start < end:
                return False
        other_match = matches_by_id[assignment["match_id"]]
        for participant in match["participant_ids"]:
            if participant in other_match["participant_ids"]:
                rest = config["minimum_rest_minutes"]
                if start < other_end + rest and other_start < end + rest:
                    return False
    return True


def schedule_matches(
    matches, venues, config, completed_match_ids, existing_schedule
):
    """Assign matches first-fit, retaining earlier assignments and statuses.

    Include match records for all existing assignments as well as new matches.
    """
    matches_by_id, venues_by_id = _validate_inputs(
        matches, venues, config, completed_match_ids, existing_schedule
    )
    schedule = {
        "assignments": [],
        "unscheduled_match_ids": list(existing_schedule["unscheduled_match_ids"]),
        "deferred_match_ids": list(existing_schedule["deferred_match_ids"]),
    }
    recorded_ids = []
    for key in ("unscheduled_match_ids", "deferred_match_ids"):
        for match_id in schedule[key]:
            if not _is_id(match_id) or match_id in recorded_ids:
                raise ValueError("Schedule status IDs must be valid and unique.")
            recorded_ids.append(match_id)

    assignments_by_id = {}
    for assignment in existing_schedule["assignments"]:
        if not isinstance(assignment, dict):
            raise ValueError("Each assignment must be a dictionary.")
        match_id = assignment.get("match_id")
        venue_id = assignment.get("venue_id")
        slot = assignment.get("slot")
        if not _is_id(match_id) or match_id not in matches_by_id:
            raise ValueError("A match record is required for every assignment.")
        if match_id in recorded_ids:
            raise ValueError("A match cannot have more than one schedule status.")
        if not _is_id(venue_id) or venue_id not in venues_by_id:
            raise ValueError("Assignment venue is not in the supplied venues.")
        if type(slot) is not int or slot < 0 or slot >= config["horizon_slots"]:
            raise ValueError("Assignment slot is outside the scheduling horizon.")
        if None in matches_by_id[match_id]["participant_ids"]:
            raise ValueError("An assigned match must have two participants.")
        if not _fits(
            matches_by_id[match_id], venues_by_id[venue_id], slot,
            schedule["assignments"], matches_by_id, config
        ):
            raise ValueError("Existing assignments have a conflict or unavailable slot.")
        saved_assignment = dict(assignment)
        schedule["assignments"].append(saved_assignment)
        assignments_by_id[match_id] = saved_assignment
        recorded_ids.append(match_id)

    for match_id in completed_match_ids:
        if match_id not in assignments_by_id:
            raise ValueError("A completed match must already have an assignment.")

    for match_id in assignments_by_id:
        start = assignments_by_id[match_id]["slot"] * config["slot_duration_minutes"]
        for dependency in matches_by_id[match_id]["depends_on"]:
            if dependency not in assignments_by_id:
                raise ValueError("An assigned match must have assigned prerequisites.")
            if dependency not in completed_match_ids:
                raise ValueError("An assigned match must have completed prerequisites.")
            dependency_end = (
                assignments_by_id[dependency]["slot"] * config["slot_duration_minutes"]
                + config["match_duration_minutes"]
            )
            if start < dependency_end:
                raise ValueError("An assigned match starts before a prerequisite ends.")

    ordered_venue_ids = sorted(venues_by_id)
    for match in matches:
        match_id = match["match_id"]
        if match_id in assignments_by_id:
            continue
        for key in ("unscheduled_match_ids", "deferred_match_ids"):
            if match_id in schedule[key]:
                schedule[key].remove(match_id)

        ready = None not in match["participant_ids"]
        for dependency in match["depends_on"]:
            if dependency not in completed_match_ids:
                ready = False
        if not ready:
            schedule["deferred_match_ids"].append(match_id)
            continue

        earliest_start = 0
        for dependency in match["depends_on"]:
            if dependency not in assignments_by_id:
                raise ValueError("A completed prerequisite must have an assignment.")
            dependency_start = assignments_by_id[dependency]["slot"]
            dependency_end = (
                dependency_start * config["slot_duration_minutes"]
                + config["match_duration_minutes"]
            )
            earliest_start = max(earliest_start, dependency_end)

        placed = False
        for slot in range(config["horizon_slots"]):
            if slot * config["slot_duration_minutes"] < earliest_start:
                continue
            for venue_id in ordered_venue_ids:
                venue = venues_by_id[venue_id]
                if _fits(match, venue, slot, schedule["assignments"], matches_by_id, config):
                    assignment = {
                        "match_id": match_id,
                        "venue_id": venue["venue_id"],
                        "slot": slot,
                    }
                    schedule["assignments"].append(assignment)
                    assignments_by_id[match_id] = assignment
                    placed = True
                    break
            if placed:
                break
        if not placed:
            schedule["unscheduled_match_ids"].append(match_id)
    return schedule

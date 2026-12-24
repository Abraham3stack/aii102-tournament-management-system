"""Measure tournament duration, match counts, rest, and venue utilization."""


def _valid_id(value):
    return isinstance(value, str) and bool(value.strip())


def calculate_metrics(
    participants, matches, results, schedule, venues, config
):
    """Calculate metrics from generated matches, assignments, and results."""
    if not isinstance(config, dict):
        raise ValueError("Configuration must be a dictionary.")
    for key in ("horizon_slots", "slot_duration_minutes", "match_duration_minutes"):
        if type(config.get(key)) is not int or config[key] <= 0:
            raise ValueError(f"{key} must be a positive integer.")
    horizon = config["horizon_slots"]
    slot_duration = config["slot_duration_minutes"]
    match_duration = config["match_duration_minutes"]

    if not isinstance(participants, list):
        raise ValueError("Participants must be a list.")
    participant_ids = []
    for participant in participants:
        if not isinstance(participant, dict):
            raise ValueError("Each participant must be a dictionary.")
        participant_id = participant.get("participant_id")
        if not _valid_id(participant_id) or participant_id in participant_ids:
            raise ValueError("Participant IDs must be non-empty and unique.")
        participant_ids.append(participant_id)

    if not isinstance(matches, list):
        raise ValueError("Matches must be a list.")
    matches_by_id = {}
    for match in matches:
        if not isinstance(match, dict) or not _valid_id(match.get("match_id")):
            raise ValueError("Each match must have a non-empty ID.")
        match_id = match["match_id"]
        if match_id in matches_by_id:
            raise ValueError("Match IDs must be unique.")
        players = match.get("participant_ids")
        if not isinstance(players, list) or len(players) != 2:
            raise ValueError("Each match must have two participant slots.")
        for player in players:
            if player is not None and (not _valid_id(player) or player not in participant_ids):
                raise ValueError("Match participants must be registered.")
        if players[0] is not None and players[0] == players[1]:
            raise ValueError("A participant cannot play against themselves.")
        matches_by_id[match_id] = match

    if not isinstance(venues, list):
        raise ValueError("Venues must be a list.")
    venues_by_id = {}
    available_minutes = 0
    for venue in venues:
        if not isinstance(venue, dict) or not _valid_id(venue.get("venue_id")):
            raise ValueError("Each venue must have a non-empty ID.")
        venue_id = venue["venue_id"]
        if venue_id in venues_by_id:
            raise ValueError("Venue IDs must be unique.")
        slots = venue.get("available_slots")
        if not isinstance(slots, list):
            raise ValueError("Venue availability must be a list.")
        seen_slots = []
        for slot in slots:
            if type(slot) is not int or slot < 0 or slot >= horizon or slot in seen_slots:
                raise ValueError("Venue availability must contain unique slots within the horizon.")
            seen_slots.append(slot)
        venues_by_id[venue_id] = venue
        available_minutes += len(slots) * slot_duration

    if not isinstance(schedule, dict):
        raise ValueError("Schedule must be a dictionary.")
    for key in ("assignments", "unscheduled_match_ids", "deferred_match_ids"):
        if not isinstance(schedule.get(key), list):
            raise ValueError(f"Schedule {key} must be a list.")
    assignments_by_id = {}
    intervals = []
    for assignment in schedule["assignments"]:
        if not isinstance(assignment, dict):
            raise ValueError("Each assignment must be a dictionary.")
        match_id = assignment.get("match_id")
        venue_id = assignment.get("venue_id")
        slot = assignment.get("slot")
        if not _valid_id(match_id) or match_id not in matches_by_id:
            raise ValueError("Each assignment must reference a known match.")
        if match_id in assignments_by_id:
            raise ValueError("A match cannot be assigned more than once.")
        if not _valid_id(venue_id) or venue_id not in venues_by_id:
            raise ValueError("Each assignment must reference a known venue.")
        if type(slot) is not int or slot < 0 or slot >= horizon:
            raise ValueError("Assignment slots must be within the horizon.")
        players = matches_by_id[match_id]["participant_ids"]
        if None in players:
            raise ValueError("An assigned match must have two resolved participants.")
        start = slot * slot_duration
        end = start + match_duration
        if end > horizon * slot_duration:
            raise ValueError("A match cannot end beyond the horizon.")
        for occupied_slot in range(slot, (end - 1) // slot_duration + 1):
            if occupied_slot not in venues_by_id[venue_id]["available_slots"]:
                raise ValueError("The venue must be available for the full match.")
        for other in intervals:
            if start < other["end"] and other["start"] < end:
                if venue_id == other["venue_id"]:
                    raise ValueError("A venue cannot host overlapping matches.")
                for player in players:
                    if player in other["players"]:
                        raise ValueError("A participant cannot play overlapping matches.")
        interval = {
            "match_id": match_id, "venue_id": venue_id, "start": start,
            "end": end, "players": players,
        }
        intervals.append(interval)
        assignments_by_id[match_id] = interval

    status_ids = list(assignments_by_id)
    for key in ("unscheduled_match_ids", "deferred_match_ids"):
        for match_id in schedule[key]:
            if not _valid_id(match_id) or match_id not in matches_by_id:
                raise ValueError("Schedule statuses must reference known matches.")
            if match_id in status_ids:
                raise ValueError("A match cannot have more than one schedule status.")
            status_ids.append(match_id)

    if not isinstance(results, dict):
        raise ValueError("Results must be keyed by match ID.")
    for match_id, result in results.items():
        if not _valid_id(match_id) or match_id not in assignments_by_id:
            raise ValueError("Results must refer to scheduled matches.")
        if not isinstance(result, dict) or result.get("match_id") != match_id:
            raise ValueError("Each result must match its match ID.")
        scores = result.get("scores")
        players = matches_by_id[match_id]["participant_ids"]
        if not isinstance(scores, dict) or set(scores) != set(players):
            raise ValueError("Result scores must match the match participants.")
        for score in scores.values():
            if type(score) is not int or score < 0:
                raise ValueError("Result scores must be non-negative integers.")

    matches_played = {}
    excluded = []
    rest_intervals = []
    for participant_id in participant_ids:
        played = []
        for interval in intervals:
            if interval["match_id"] in results and participant_id in interval["players"]:
                played.append(interval)
        played.sort(key=lambda interval: interval["start"])
        matches_played[participant_id] = len(played)
        if len(played) < 2:
            excluded.append(participant_id)
        else:
            for index in range(1, len(played)):
                rest_intervals.append(played[index]["start"] - played[index - 1]["end"])

    duration = 0
    if intervals:
        earliest = min(interval["start"] for interval in intervals)
        latest = max(interval["end"] for interval in intervals)
        duration = latest - earliest
    mean_rest = None
    minimum_rest = None
    if rest_intervals:
        mean_rest = sum(rest_intervals) / len(rest_intervals)
        minimum_rest = min(rest_intervals)
    utilization = None
    if available_minutes:
        utilization = len(intervals) * match_duration / available_minutes * 100
    return {
        "generated_match_count": len(matches_by_id),
        "scheduled_match_count": len(assignments_by_id),
        "unscheduled_match_count": len(matches_by_id) - len(assignments_by_id),
        "completed_match_count": len(results),
        "tournament_duration_minutes": duration,
        "mean_rest_minutes": mean_rest,
        "minimum_rest_minutes": minimum_rest,
        "excluded_participant_ids": excluded,
        "venue_utilization_percent": utilization,
        "matches_played_per_participant": matches_played,
    }

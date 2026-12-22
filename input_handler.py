"""Collect and validate input without placing tournament logic in the UI."""

import participants


def _read_integer(prompt, minimum=None, maximum=None, default=None):
    while True:
        text = input(prompt).strip()
        if not text and default is not None:
            value = default
        else:
            try:
                value = int(text)
            except ValueError:
                print("Enter a whole number.")
                continue
        if minimum is not None and value < minimum:
            print(f"Enter a number of at least {minimum}.")
        elif maximum is not None and value > maximum:
            print(f"Enter a number no greater than {maximum}.")
        else:
            return value


def _read_choice(prompt, choices):
    while True:
        value = input(prompt).strip().lower()
        if value in choices:
            return value
        print("Choose one of: " + ", ".join(choices) + ".")


def _read_venue_slots(horizon):
    while True:
        text = input(
            f"Available slots (0 to {horizon - 1}, comma-separated; blank for none): "
        ).strip()
        if not text:
            return []
        try:
            slots = [int(item.strip()) for item in text.split(",")]
        except ValueError:
            print("Enter comma-separated whole-number slots.")
            continue
        if any(slot < 0 or slot >= horizon for slot in slots):
            print("Every slot must be within the scheduling horizon.")
        elif len(slots) != len(set(slots)):
            print("Available slots must not be repeated.")
        else:
            return slots


def _match_participants(match):
    if not isinstance(match, dict):
        raise ValueError("Match must be a dictionary.")
    ids = match.get("participant_ids")
    if (
        not isinstance(ids, list) or len(ids) != 2
        or any(not isinstance(item, str) or not item.strip() for item in ids)
        or ids[0] == ids[1]
    ):
        raise ValueError("Match must have two distinct participant IDs.")
    return ids


def collect_participant_record(participant_records):
    """Collect and register one participant, retrying invalid entries."""
    participants.validate_participants(participant_records)
    while True:
        participant_id = input("Participant ID: ")
        name = input("Participant name: ")
        try:
            return participants.register_participant(participant_records, participant_id, name)
        except ValueError as error:
            print(error)


def collect_tournament_input():
    """Collect tournament participants, configuration, and raw venue details."""
    count = _read_integer("Number of participants (at least 2): ", minimum=2)
    records = []
    for _ in range(count):
        records = collect_participant_record(records)

    while True:
        format_name = _read_choice(
            "Format (league, knockout, group_to_knockout): ",
            ("league", "knockout", "group_to_knockout"),
        )
        if format_name != "group_to_knockout" or count >= 4:
            break
        print("Group-to-knockout requires at least four participants.")
    if format_name == "group_to_knockout":
        group_count = _read_integer(
            f"Number of groups (2 to {count // 2}): ", minimum=2, maximum=count // 2
        )
    else:
        group_count = _read_integer("Number of groups (at least 1): ", minimum=1)
    random_seed = _read_integer("Random seed: ")
    result_mode = _read_choice("Result mode (manual, random): ", ("manual", "random"))
    horizon = _read_integer("Scheduling horizon in slots: ", minimum=1)
    slot_duration = _read_integer("Slot duration in minutes [60]: ", minimum=1, default=60)
    match_duration = _read_integer("Match duration in minutes [60]: ", minimum=1, default=60)
    rest = _read_integer("Minimum rest in minutes: ", minimum=0)
    score_min = _read_integer("Minimum random score [0]: ", minimum=0, default=0)
    score_max = _read_integer(
        f"Maximum random score [5] (at least {score_min}): ",
        minimum=score_min, default=5,
    )

    venue_count = _read_integer("Number of venues: ", minimum=0)
    venue_details = []
    for index in range(venue_count):
        while True:
            name = input(f"Venue {index + 1} name: ").strip()
            if name:
                break
            print("Venue name must not be empty.")
        venue_details.append({"name": name, "available_slots": _read_venue_slots(horizon)})

    return {
        "participants": records,
        "venue_details": venue_details,
        "config": {
            "format": format_name, "group_count": group_count, "random_seed": random_seed,
            "result_mode": result_mode, "horizon_slots": horizon,
            "slot_duration_minutes": slot_duration, "match_duration_minutes": match_duration,
            "minimum_rest_minutes": rest, "random_score_min": score_min,
            "random_score_max": score_max,
        },
    }


def collect_manual_scores(match):
    """Collect a non-negative score for each match participant."""
    first, second = _match_participants(match)
    return (
        _read_integer(f"Score for {first}: ", minimum=0),
        _read_integer(f"Score for {second}: ", minimum=0),
    )


def collect_manual_knockout_winner(match):
    """Collect one of the two participant IDs as the tied match winner."""
    ids = _match_participants(match)
    while True:
        winner = input(f"Winner ID ({ids[0]} or {ids[1]}): ")
        if winner in ids:
            return winner
        print("Winner must be one of the match participants.")

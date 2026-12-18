"""Knockout bracket progression, prerequisites, byes, and tie-break coordination."""

from copy import deepcopy


def _valid_id(value):
    return isinstance(value, str) and bool(value.strip())


def _validate_match_number(number):
    if type(number) is not int or number < 1:
        raise ValueError("The first match number must be a positive integer.")


def _draw_participants(result):
    if not isinstance(result, dict) or not isinstance(result.get("scores"), dict):
        raise ValueError("The result must contain two participant scores.")
    scores = result["scores"]
    participants = list(scores)
    if len(participants) != 2 or not all(_valid_id(item) for item in participants):
        raise ValueError("The result must contain two valid participant IDs.")
    for score in scores.values():
        if type(score) is not int or score < 0:
            raise ValueError("Scores must be non-negative integers.")
    if scores[participants[0]] != scores[participants[1]]:
        raise ValueError("The match is not a draw.")
    return participants


def _make_round(pairs, byes, round_number, first_match_number, depends_on):
    matches = []
    number = first_match_number
    for first, second, rematch in pairs:
        matches.append({
            "match_id": f"M{number:03d}",
            "participant_ids": [first, second],
            "stage": "knockout",
            "group_id": None,
            "round_number": round_number,
            "depends_on": list(depends_on),
            "same_group_rematch": rematch,
        })
        number += 1
    return {
        "round_number": round_number,
        "matches": matches,
        "bye_advances": [
            {"participant_id": participant_id, "round_number": round_number}
            for participant_id in byes
        ],
    }, number


def create_bracket(
    qualifiers, format_name, first_match_number, depends_on=None
):
    """Create the opening round from qualifiers in the caller's chosen order."""
    _validate_match_number(first_match_number)
    if format_name not in ("knockout", "group_to_knockout"):
        raise ValueError("Unsupported knockout format.")
    if not isinstance(qualifiers, list) or len(qualifiers) < 2:
        raise ValueError("At least two qualifiers are required.")
    if depends_on is None:
        depends_on = []
    if not isinstance(depends_on, list):
        raise ValueError("Prerequisites must be a list of match IDs.")
    if any(not _valid_id(item) for item in depends_on):
        raise ValueError("Prerequisites must be non-empty match IDs.")
    if len(set(depends_on)) != len(depends_on):
        raise ValueError("Prerequisite match IDs must be unique.")

    participant_ids = []
    participant_group_ids = {}
    for qualifier in qualifiers:
        if not isinstance(qualifier, dict):
            raise ValueError("Each qualifier must be a dictionary.")
        participant_id = qualifier.get("participant_id")
        group_id = qualifier.get("group_id")
        if not _valid_id(participant_id) or participant_id in participant_group_ids:
            raise ValueError("Qualifier IDs must be non-empty and unique.")
        if format_name == "knockout" and group_id is not None:
            raise ValueError("Pure knockout qualifiers must not have a group.")
        if format_name == "group_to_knockout" and not _valid_id(group_id):
            raise ValueError("Group knockout qualifiers must have a group ID.")
        participant_ids.append(participant_id)
        participant_group_ids[participant_id] = group_id

    byes = []
    if format_name == "knockout":
        target_size = 1
        while target_size < len(participant_ids):
            target_size *= 2
        bye_count = target_size - len(participant_ids)
        byes = participant_ids[:bye_count]
        participant_ids = participant_ids[bye_count:]
    elif len(participant_ids) % 2:
        raise ValueError("Group knockout qualifiers must form complete pairs.")

    pairs = []
    for index in range(0, len(participant_ids), 2):
        first = participant_ids[index]
        second = participant_ids[index + 1]
        rematch = (
            format_name == "group_to_knockout"
            and participant_group_ids[first] == participant_group_ids[second]
        )
        pairs.append((first, second, rematch))
    first_round, next_number = _make_round(
        pairs, byes, 1, first_match_number, depends_on
    )
    for match in first_round["matches"]:
        if match["match_id"] in depends_on:
            raise ValueError("A knockout match ID cannot reuse a prerequisite ID.")
    bracket = {
        "format": format_name,
        "participant_group_ids": participant_group_ids,
        "rounds": [first_round],
        "champion_id": None,
    }
    return {
        "bracket": bracket,
        "ready_matches": first_round["matches"],
        "next_match_number": next_number,
    }


def resolve_manual_draw(result, winner_id):
    """Return a drawn result with the selected winner recorded."""
    participants = _draw_participants(result)
    if winner_id not in participants:
        raise ValueError("The winner must be a participant in the match.")
    resolved = deepcopy(result)
    resolved["winner_id"] = winner_id
    resolved["tie_break_method"] = "manual_selection"
    return resolved


def resolve_random_draw(result, rng):
    """Return a drawn result with a winner chosen by the supplied generator."""
    participants = _draw_participants(result)
    resolved = deepcopy(result)
    resolved["winner_id"] = rng.choice(participants)
    resolved["tie_break_method"] = "seeded_random"
    return resolved


def advance_bracket(bracket, results_by_match, first_match_number):
    """Advance a complete round without changing the supplied bracket."""
    _validate_match_number(first_match_number)
    if not isinstance(bracket, dict) or bracket.get("format") not in (
        "knockout", "group_to_knockout"
    ):
        raise ValueError("Invalid knockout bracket.")
    if bracket.get("champion_id") is not None:
        raise ValueError("The bracket already has a champion.")
    rounds = bracket.get("rounds")
    group_ids = bracket.get("participant_group_ids")
    if not isinstance(rounds, list) or not rounds or not isinstance(group_ids, dict):
        raise ValueError("The bracket must contain rounds and participant groups.")
    for participant_id, group_id in group_ids.items():
        if not _valid_id(participant_id):
            raise ValueError("Bracket participant IDs must be non-empty strings.")
        if bracket["format"] == "knockout" and group_id is not None:
            raise ValueError("Pure knockout participants must not have a group.")
        if bracket["format"] == "group_to_knockout" and not _valid_id(group_id):
            raise ValueError("Group knockout participants must have a group ID.")
    if not isinstance(results_by_match, dict):
        raise ValueError("Results must be keyed by match ID.")
    expected_entrants = len(group_ids)
    for index, previous_round in enumerate(rounds):
        if not isinstance(previous_round, dict):
            raise ValueError("Invalid knockout round.")
        previous_matches = previous_round.get("matches")
        previous_byes = previous_round.get("bye_advances")
        if (
            previous_round.get("round_number") != index + 1
            or not isinstance(previous_matches, list)
            or not isinstance(previous_byes, list)
            or len(previous_matches) * 2 + len(previous_byes) != expected_entrants
        ):
            raise ValueError("The bracket has an incomplete or inconsistent round.")
        expected_entrants = len(previous_matches) + len(previous_byes)
    current_round = rounds[-1]
    if not isinstance(current_round, dict):
        raise ValueError("Invalid knockout round.")
    round_number = current_round.get("round_number")
    matches = current_round.get("matches")
    byes = current_round.get("bye_advances")
    if type(round_number) is not int or round_number < 1:
        raise ValueError("Invalid knockout round number.")
    if not isinstance(matches, list) or not matches or not isinstance(byes, list):
        raise ValueError("A knockout round must have matches and a bye list.")

    entrants = []
    seen_participants = []
    for bye in byes:
        if not isinstance(bye, dict) or bye.get("round_number") != round_number:
            raise ValueError("Invalid bye advance.")
        participant_id = bye.get("participant_id")
        if not _valid_id(participant_id) or participant_id not in group_ids:
            raise ValueError("Invalid bye participant.")
        if participant_id in seen_participants:
            raise ValueError("Invalid bye participant.")
        entrants.append(participant_id)
        seen_participants.append(participant_id)

    completed_ids = []
    for match in matches:
        if not isinstance(match, dict) or not _valid_id(match.get("match_id")):
            raise ValueError("Invalid knockout match.")
        match_id = match["match_id"]
        participants = match.get("participant_ids")
        if match_id in completed_ids or match.get("round_number") != round_number:
            raise ValueError("Invalid or duplicate knockout match.")
        if not isinstance(participants, list) or len(participants) != 2:
            raise ValueError("A knockout match must have two participants.")
        for participant_id in participants:
            if not _valid_id(participant_id) or participant_id not in group_ids:
                raise ValueError("Invalid knockout participant.")
            if participant_id in seen_participants:
                raise ValueError("A participant cannot appear twice in a round.")
            seen_participants.append(participant_id)
        result = results_by_match.get(match_id)
        if not isinstance(result, dict) or result.get("match_id") != match_id:
            raise ValueError("A result is required for every match in the round.")
        scores = result.get("scores")
        if not isinstance(scores, dict) or set(scores) != set(participants):
            raise ValueError("Result participants must match the match.")
        for score in scores.values():
            if type(score) is not int or score < 0:
                raise ValueError("Scores must be non-negative integers.")
        winner = result.get("winner_id")
        if winner not in participants:
            raise ValueError("Each match must have a valid winner.")
        first, second = participants
        if scores[first] == scores[second]:
            if result.get("tie_break_method") not in ("manual_selection", "seeded_random"):
                raise ValueError("A drawn match must have a recorded tie-break.")
        elif scores[winner] != max(scores.values()) or result.get("tie_break_method") is not None:
            raise ValueError("The winner must match the scores.")
        entrants.append(winner)
        completed_ids.append(match_id)

    updated = deepcopy(bracket)
    if len(entrants) == 1:
        updated["champion_id"] = entrants[0]
        return {
            "bracket": updated, "ready_matches": [], "champion_id": entrants[0],
            "next_match_number": first_match_number,
        }

    pairs = []
    remaining = list(entrants)
    while len(remaining) >= 2:
        first = remaining.pop(0)
        second_index = 0
        if bracket["format"] == "group_to_knockout":
            for index in range(len(remaining)):
                if group_ids[remaining[index]] != group_ids[first]:
                    second_index = index
                    break
        second = remaining.pop(second_index)
        rematch = (
            bracket["format"] == "group_to_knockout"
            and group_ids[first] == group_ids[second]
        )
        pairs.append((first, second, rematch))
    next_round, next_number = _make_round(
        pairs, remaining, round_number + 1, first_match_number, completed_ids
    )
    existing_match_ids = []
    for old_round in rounds:
        if not isinstance(old_round, dict) or not isinstance(old_round.get("matches"), list):
            raise ValueError("Invalid knockout round.")
        for old_match in old_round["matches"]:
            if not isinstance(old_match, dict) or not _valid_id(old_match.get("match_id")):
                raise ValueError("Invalid knockout match.")
            existing_match_ids.append(old_match["match_id"])
            dependencies = old_match.get("depends_on")
            if not isinstance(dependencies, list) or any(
                not _valid_id(item) for item in dependencies
            ):
                raise ValueError("Invalid knockout match prerequisites.")
            existing_match_ids.extend(dependencies)
    for match in next_round["matches"]:
        if match["match_id"] in existing_match_ids:
            raise ValueError("The next match number would duplicate a match ID.")
    updated["rounds"].append(next_round)
    return {
        "bracket": updated, "ready_matches": updated["rounds"][-1]["matches"],
        "champion_id": None, "next_match_number": next_number,
    }

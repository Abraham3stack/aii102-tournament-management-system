"""Manual score entry and seeded-random score generation."""

import random


def _validate_match(match):
    if not isinstance(match, dict):
        raise ValueError("A match must be a dictionary.")
    match_id = match.get("match_id")
    if not isinstance(match_id, str) or not match_id.strip():
        raise ValueError("A match must have a non-empty ID.")
    participant_ids = match.get("participant_ids")
    if not isinstance(participant_ids, list) or len(participant_ids) != 2:
        raise ValueError("A match must have two participants.")
    if any(not isinstance(item, str) or not item.strip() for item in participant_ids):
        raise ValueError("Participant IDs must be non-empty strings.")
    if participant_ids[0] == participant_ids[1]:
        raise ValueError("A participant cannot play against themselves.")


def _validate_result_number(number):
    if type(number) is not int or number < 1:
        raise ValueError("Result numbers must be positive integers.")


def create_result(match, score_a, score_b, result_number):
    """Create a result for a playable match without changing it."""
    _validate_match(match)
    _validate_result_number(result_number)
    if any(type(score) is not int or score < 0 for score in (score_a, score_b)):
        raise ValueError("Scores must be non-negative integers.")
    first, second = match["participant_ids"]
    winner = first if score_a > score_b else second if score_b > score_a else None
    return {
        "result_id": f"R{result_number:03d}",
        "match_id": match["match_id"],
        "scores": {first: score_a, second: score_b},
        "winner_id": winner,
        "tie_break_method": None,
    }


def generate_random_results(matches, config, rng, first_result_number):
    """Generate results for the scheduled matches supplied by the caller."""
    if not isinstance(matches, list):
        raise ValueError("Matches must be a list.")
    if not isinstance(config, dict):
        raise ValueError("Configuration must be a dictionary.")
    minimum = config.get("random_score_min", 0)
    maximum = config.get("random_score_max", 5)
    if (
        type(minimum) is not int or type(maximum) is not int
        or minimum < 0 or maximum < minimum
    ):
        raise ValueError("Score bounds must be non-negative integers in ascending order.")
    if not isinstance(rng, random.Random):
        raise ValueError("A dedicated random generator is required.")
    _validate_result_number(first_result_number)
    seen = set()
    for match in matches:
        _validate_match(match)
        if match["match_id"] in seen:
            raise ValueError("Match IDs must be unique.")
        seen.add(match["match_id"])

    generated = {}
    for number, match in enumerate(matches, first_result_number):
        generated[match["match_id"]] = create_result(
            match, rng.randint(minimum, maximum), rng.randint(minimum, maximum), number
        )
    return generated

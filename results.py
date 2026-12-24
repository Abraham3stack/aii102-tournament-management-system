"""Manual score entry and seeded-random score generation."""

def create_result(match, score_a, score_b, result_number):
    """Validates scores and creates a result record."""
    if (
        isinstance(score_a, bool)
        or isinstance(score_b, bool)
        or not isinstance(score_a, int)
        or not isinstance(score_b, int)
    ):
        raise ValueError("Scores must be integers and cannot be boolean values.")

    if score_a < 0 or score_b < 0:
        raise ValueError("Scores must be non-negative integers.")

    team_a = match.get("team_a") or match.get("participant_a")
    team_b = match.get("team_b") or match.get("participant_b")
    match_id = match.get("match_id")

    if not team_a or not team_b:
        raise ValueError(f"Match {match_id} is missing participant IDs.")

    if score_a > score_b:
        winner_id = team_a
    elif score_b > score_a:
        winner_id = team_b
    else:
        winner_id = None  

    return {
        "result_number": result_number,
        "match_id": match_id,
        "team_a": team_a,
        "team_b": team_b,
        "score_a": score_a,
        "score_b": score_b,
        "winner_id": winner_id,
    }

def generate_random_results(matches, config, rng, first_result_number):
    """Generates seeded results for supplied matches."""
    results = []
    min_score = config.get("min_score", 0)
    max_score = config.get("max_score", 5)
    current_result_number = first_result_number

    for match in matches:
        stage = str(match.get("stage", "")).upper()

        score_a = rng.randint(min_score, max_score)
        score_b = rng.randint(min_score, max_score)

        is_knockout_stage = stage in {"KNOCKOUT", "QUARTERFINAL", "SEMIFINAL", "FINAL"}
        while is_knockout_stage and score_a == score_b:
            score_a += rng.randint(0, 1)
            score_b += rng.randint(0, 1)

        result = create_result(match, score_a, score_b, current_result_number)
        results.append(result)
        current_result_number += 1

    return results
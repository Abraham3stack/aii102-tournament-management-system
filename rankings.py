"""Standings and ranking according to the assignment's specified criteria."""


def _valid_id(value):
    return isinstance(value, str) and bool(value.strip())


def _standing_ids(standings):
    if not isinstance(standings, list):
        raise ValueError("Standings must be a list.")
    ids = []
    for row in standings:
        if not isinstance(row, dict) or not _valid_id(row.get("participant_id")):
            raise ValueError("Each standing must have a valid participant ID.")
        participant_id = row["participant_id"]
        if participant_id in ids:
            raise ValueError("Standing participant IDs must be unique.")
        ids.append(participant_id)
    return ids


def _validate_match(match):
    if not isinstance(match, dict) or not _valid_id(match.get("match_id")):
        raise ValueError("Each match must have a valid ID.")
    players = match.get("participant_ids")
    if (
        not isinstance(players, list) or len(players) != 2
        or not all(_valid_id(player) for player in players)
        or players[0] == players[1]
    ):
        raise ValueError("Each match must have two distinct participants.")


def _validate_match_result(match, result):
    _validate_match(match)
    players = match["participant_ids"]
    if (
        not isinstance(result, dict) or result.get("match_id") != match["match_id"]
        or not _valid_id(result.get("result_id"))
    ):
        raise ValueError("Each match must have a matching result with a valid ID.")
    scores = result.get("scores")
    if not isinstance(scores, dict) or set(scores) != set(players):
        raise ValueError("Result scores must match the match participants.")
    if any(type(score) is not int or score < 0 for score in scores.values()):
        raise ValueError("Scores must be non-negative integers.")
    winner = result.get("winner_id")
    tie_break = result.get("tie_break_method")
    if "winner_id" not in result or "tie_break_method" not in result:
        raise ValueError("A result must include its winner and tie-break method.")
    first, second = players
    if scores[first] == scores[second]:
        if winner is None:
            if tie_break is not None:
                raise ValueError("An unresolved draw cannot have a tie-break method.")
        elif winner not in players or tie_break not in ("manual_selection", "seeded_random"):
            raise ValueError("A resolved draw must identify its winner and tie-break.")
        elif match.get("stage") in ("league", "group"):
            raise ValueError("League and group draws cannot have a tie-break.")
    else:
        expected = first if scores[first] > scores[second] else second
        if winner != expected or tie_break is not None:
            raise ValueError("The winner must match the scores.")


def calculate_standings(participant_ids, matches, results):
    """Calculate standings from supplied completed matches."""
    if not isinstance(participant_ids, list):
        raise ValueError("Participant IDs must be a list.")
    if any(not _valid_id(item) for item in participant_ids):
        raise ValueError("Participant IDs must be non-empty strings.")
    if len(set(participant_ids)) != len(participant_ids):
        raise ValueError("Participant IDs must be unique.")
    if not isinstance(matches, list) or not isinstance(results, dict):
        raise ValueError("Matches must be a list and results must be a dictionary.")

    rows = {
        participant_id: {
            "participant_id": participant_id, "played": 0, "wins": 0,
            "draws": 0, "losses": 0, "scores_for": 0, "scores_against": 0,
            "score_difference": 0, "points": 0, "rank": 0,
        }
        for participant_id in participant_ids
    }
    seen = set()
    result_ids = set()
    for match in matches:
        if not isinstance(match, dict) or not _valid_id(match.get("match_id")):
            raise ValueError("Each match must have a valid ID.")
        match_id = match["match_id"]
        if match_id in seen:
            raise ValueError("Match IDs must be unique.")
        seen.add(match_id)
        result = results.get(match_id)
        _validate_match_result(match, result)
        if result["result_id"] in result_ids:
            raise ValueError("Result IDs must be unique.")
        result_ids.add(result["result_id"])
        first, second = match["participant_ids"]
        if first not in rows or second not in rows:
            raise ValueError("Match participants must be included in the standings.")
        score_a, score_b = result["scores"][first], result["scores"][second]
        for player, scored, conceded in ((first, score_a, score_b), (second, score_b, score_a)):
            row = rows[player]
            row["played"] += 1
            row["scores_for"] += scored
            row["scores_against"] += conceded
            if scored > conceded:
                row["wins"] += 1
                row["points"] += 3
            elif scored == conceded:
                row["draws"] += 1
                row["points"] += 1
            else:
                row["losses"] += 1
    if set(results) != seen:
        raise ValueError("Results must correspond exactly to the supplied matches.")
    for row in rows.values():
        row["score_difference"] = row["scores_for"] - row["scores_against"]
    ordered = sorted(
        rows.values(),
        key=lambda row: (
            -row["points"], -row["score_difference"], -row["scores_for"],
            row["participant_id"],
        ),
    )
    for rank, row in enumerate(ordered, 1):
        row["rank"] = rank
    return ordered


def select_top_two(standings):
    """Return the first two IDs from already ordered group standings."""
    ids = _standing_ids(standings)
    if len(ids) < 2:
        raise ValueError("At least two standings are required.")
    return ids[:2]


def determine_champion(
    format_name, standings, bracket, matches, results_by_match
):
    """Return the champion only when the relevant tournament is complete."""
    if format_name not in ("league", "knockout", "group_to_knockout"):
        raise ValueError("Unknown tournament format.")
    standing_ids = _standing_ids(standings)
    if not isinstance(matches, list) or not isinstance(results_by_match, dict):
        raise ValueError("Matches must be a list and results must be a dictionary.")
    matches_by_id = {}
    for match in matches:
        _validate_match(match)
        match_id = match["match_id"]
        if match_id in matches_by_id:
            raise ValueError("Match IDs must be unique.")
        matches_by_id[match_id] = match
    result_ids = set()
    for match_id, result in results_by_match.items():
        if match_id not in matches_by_id:
            raise ValueError("Results must refer to generated matches.")
        _validate_match_result(matches_by_id[match_id], result)
        if result["result_id"] in result_ids:
            raise ValueError("Result IDs must be unique.")
        result_ids.add(result["result_id"])

    if format_name == "league":
        completed = [match for match in matches if match["match_id"] in results_by_match]
        calculated = calculate_standings(standing_ids, completed, results_by_match)
        if len(standings) != len(calculated) or any(
            any(row.get(key) != value for key, value in expected.items())
            for row, expected in zip(standings, calculated)
        ):
            raise ValueError("League standings must match the recorded results.")
        if not matches or len(results_by_match) != len(matches):
            return None
        return calculated[0]["participant_id"]

    if bracket is None:
        return None
    if not isinstance(bracket, dict) or bracket.get("format") != format_name:
        raise ValueError("Invalid knockout bracket.")
    rounds = bracket.get("rounds")
    participant_groups = bracket.get("participant_group_ids")
    if not isinstance(participant_groups, dict) or not participant_groups:
        raise ValueError("A knockout bracket must contain participant groups.")
    if not isinstance(rounds, list) or not rounds:
        raise ValueError("A knockout bracket must contain rounds.")
    for number, round_record in enumerate(rounds, 1):
        if (
            not isinstance(round_record, dict)
            or type(round_record.get("round_number")) is not int
            or round_record["round_number"] != number
            or not isinstance(round_record.get("matches"), list)
            or not isinstance(round_record.get("bye_advances"), list)
        ):
            raise ValueError("Invalid knockout round.")
    champion = bracket.get("champion_id")
    if "champion_id" not in bracket or (champion is not None and not _valid_id(champion)):
        raise ValueError("Invalid bracket champion.")
    if champion is None:
        return None
    final_matches = rounds[-1].get("matches")
    if len(final_matches) != 1 or rounds[-1]["bye_advances"]:
        raise ValueError("A completed bracket must contain one final match and no byes.")
    bracket_match_ids = set()
    for round_record in rounds:
        for match in round_record["matches"]:
            _validate_match(match)
            match_id = match["match_id"]
            if match_id in bracket_match_ids:
                raise ValueError("Bracket match IDs must be unique.")
            bracket_match_ids.add(match_id)
            if match_id not in matches_by_id:
                raise ValueError("Bracket matches must be generated matches.")
            if match["participant_ids"] != matches_by_id[match_id]["participant_ids"]:
                raise ValueError("Bracket participants must match the generated match.")
    if not bracket_match_ids.issubset(results_by_match):
        return None
    final = final_matches[0]
    final_id = final["match_id"]
    if results_by_match[final_id]["winner_id"] != champion:
        raise ValueError("The bracket champion must match the final result.")
    return champion

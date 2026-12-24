"""Present supplied tournament data in the terminal."""


def _show_value(value):
    return "Unavailable" if value is None else str(value)


def _valid_id(value):
    return isinstance(value, str) and bool(value.strip())


def show_participants(participants):
    """Display participant IDs and names."""
    if not isinstance(participants, list):
        raise ValueError("Participants must be a list.")
    print("\nParticipants")
    if not participants:
        print("None")
    for participant in participants:
        if not isinstance(participant, dict):
            raise ValueError("Each participant must be a dictionary.")
        print(f'{_show_value(participant.get("participant_id"))}: '
              f'{_show_value(participant.get("name"))}')


def show_groups(groups, participants):
    """Display group membership with participant names."""
    if not isinstance(groups, list) or not isinstance(participants, list):
        raise ValueError("Groups and participants must be lists.")
    names = {}
    for participant in participants:
        if not isinstance(participant, dict) or not _valid_id(participant.get("participant_id")):
            raise ValueError("Each participant must have an ID.")
        if participant["participant_id"] in names:
            raise ValueError("Participant IDs must be unique.")
        names[participant["participant_id"]] = participant.get("name")
    print("\nGroups")
    if not groups:
        print("None")
    for group in groups:
        if not isinstance(group, dict) or not isinstance(group.get("participant_ids"), list):
            raise ValueError("Each group must contain participant IDs.")
        print(f'Group {_show_value(group.get("group_id"))}')
        for participant_id in group["participant_ids"]:
            if not _valid_id(participant_id):
                raise ValueError("Group participant IDs must be non-empty strings.")
            print(f'  {_show_value(participant_id)}: {_show_value(names.get(participant_id))}')


def show_fixtures(matches, schedule):
    """Display fixtures and the supplied schedule statuses."""
    if not isinstance(matches, list) or not isinstance(schedule, dict):
        raise ValueError("Matches must be a list and schedule must be a dictionary.")
    assignments = schedule.get("assignments")
    unscheduled = schedule.get("unscheduled_match_ids")
    deferred = schedule.get("deferred_match_ids")
    if not all(isinstance(value, list) for value in (assignments, unscheduled, deferred)):
        raise ValueError("Schedule must contain assignment and status lists.")
    by_id = {}
    for assignment in assignments:
        if not isinstance(assignment, dict) or not _valid_id(assignment.get("match_id")):
            raise ValueError("Each assignment must have a match ID.")
        if assignment["match_id"] in by_id:
            raise ValueError("A match cannot have more than one schedule status.")
        by_id[assignment["match_id"]] = assignment
    status_ids = set(by_id)
    for match_id in unscheduled + deferred:
        if not _valid_id(match_id) or match_id in status_ids:
            raise ValueError("Schedule status IDs must be valid and unique.")
        status_ids.add(match_id)
    print("\nFixtures and schedule")
    if not matches:
        print("None")
    for match in matches:
        if not isinstance(match, dict) or not isinstance(match.get("participant_ids"), list):
            raise ValueError("Each match must contain participant IDs.")
        players = match["participant_ids"]
        if len(players) != 2:
            raise ValueError("Each match must have two participant slots.")
        match_id = match.get("match_id")
        if match_id is not None and not _valid_id(match_id):
            raise ValueError("Match IDs must be non-empty strings.")
        assignment = by_id.get(match_id)
        if assignment is not None:
            status = (f'scheduled; venue {_show_value(assignment.get("venue_id"))}; '
                      f'slot {_show_value(assignment.get("slot"))}')
        elif match_id in unscheduled:
            status = "unscheduled"
        elif match_id in deferred:
            status = "deferred"
        else:
            status = "status unavailable"
        print(f'{_show_value(match_id)}: {_show_value(players[0])} vs '
              f'{_show_value(players[1])} | {status}')


def show_results(matches, results_by_match):
    """Display supplied scores without calculating results."""
    if not isinstance(matches, list) or not isinstance(results_by_match, dict):
        raise ValueError("Matches must be a list and results must be a dictionary.")
    print("\nMatch results")
    if not matches:
        print("None")
    for match in matches:
        if not isinstance(match, dict) or not isinstance(match.get("participant_ids"), list):
            raise ValueError("Each match must contain participant IDs.")
        players = match["participant_ids"]
        if len(players) != 2:
            raise ValueError("Each match must have two participant slots.")
        match_id = match.get("match_id")
        if match_id is not None and not _valid_id(match_id):
            raise ValueError("Match IDs must be non-empty strings.")
        if any(player is not None and not _valid_id(player) for player in players):
            raise ValueError("Match participant IDs must be non-empty strings or None.")
        result = results_by_match.get(match_id)
        if result is None:
            print(f"{_show_value(match_id)}: No result")
            continue
        if not isinstance(result, dict) or not isinstance(result.get("scores"), dict):
            raise ValueError("Each result must contain scores.")
        scores = result["scores"]
        print(f'{_show_value(match_id)}: {_show_value(players[0])} '
              f'{_show_value(scores.get(players[0]))} - {_show_value(scores.get(players[1]))} '
              f'{_show_value(players[1])} | winner: {_show_value(result.get("winner_id"))}')
        if result.get("tie_break_method") is not None:
            print(f'  Tie-break: {result["tie_break_method"]}')


def show_standings(standings):
    """Display supplied standing rows."""
    if not isinstance(standings, list):
        raise ValueError("Standings must be a list.")
    print("\nStandings")
    print("Rank | Participant | Played | Wins | Draws | Losses | For | Against | Difference | Points")
    if not standings:
        print("None")
    fields = ("rank", "participant_id", "played", "wins", "draws", "losses",
              "scores_for", "scores_against", "score_difference", "points")
    for row in standings:
        if not isinstance(row, dict):
            raise ValueError("Each standing must be a dictionary.")
        print(" | ".join(_show_value(row.get(field)) for field in fields))


def show_bracket(bracket):
    """Display the supplied knockout rounds, byes, and champion."""
    if not isinstance(bracket, dict) or not isinstance(bracket.get("rounds"), list):
        raise ValueError("A bracket must contain a list of rounds.")
    print("\nKnockout bracket")
    for round_record in bracket["rounds"]:
        if (not isinstance(round_record, dict)
                or not isinstance(round_record.get("matches"), list)
                or not isinstance(round_record.get("bye_advances"), list)):
            raise ValueError("Each round must contain matches and byes.")
        print(f'Round {_show_value(round_record.get("round_number"))}')
        for match in round_record["matches"]:
            if not isinstance(match, dict) or not isinstance(match.get("participant_ids"), list):
                raise ValueError("Each bracket match must contain participant IDs.")
            players = match["participant_ids"]
            if len(players) != 2:
                raise ValueError("Each bracket match must have two participant slots.")
            print(f'  {_show_value(match.get("match_id"))}: '
                  f'{_show_value(players[0])} vs {_show_value(players[1])}')
        for bye in round_record["bye_advances"]:
            if not isinstance(bye, dict):
                raise ValueError("Each bye must be a dictionary.")
            print(f'  Bye: {_show_value(bye.get("participant_id"))}')
    print(f'Champion: {_show_value(bracket.get("champion_id"))}')


def show_summary(champion_id, metrics):
    """Display the supplied champion and metrics."""
    if not isinstance(metrics, dict):
        raise ValueError("Metrics must be a dictionary.")
    print("\nTournament summary")
    print(f"Champion: {_show_value(champion_id)}")
    for name, value in metrics.items():
        print(f"{name}: {_show_value(value)}")


def show_error(message):
    """Display a user-facing error."""
    if not isinstance(message, str):
        raise ValueError("An error message must be a string.")
    print(f"Error: {message}")

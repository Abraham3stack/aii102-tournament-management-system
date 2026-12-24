"""League pairing generation, independent of schedule assignment."""


def generate_round_robin_fixtures(
    participant_ids, first_match_number, group_id=None
):
    """Generate each pair once in input order, without creating bye matches."""
    if not isinstance(participant_ids, list):
        raise ValueError("Participant IDs must be a list.")
    if type(first_match_number) is not int or first_match_number < 1:
        raise ValueError("First match number must be a positive integer.")
    if group_id is not None and (not isinstance(group_id, str) or not group_id.strip()):
        raise ValueError("Group ID must be a non-empty string or None.")
    seen = set()
    for participant_id in participant_ids:
        if not isinstance(participant_id, str) or not participant_id.strip():
            raise ValueError("Participant IDs must be non-empty strings.")
        if participant_id in seen:
            raise ValueError("Participant IDs must be unique.")
        seen.add(participant_id)

    matches = []
    number = first_match_number
    for index, first in enumerate(participant_ids):
        for second in participant_ids[index + 1:]:
            matches.append({
                "match_id": f"M{number:03d}",
                "participant_ids": [first, second],
                "stage": "group" if group_id is not None else "league",
                "group_id": group_id,
                "round_number": None,
                "depends_on": [],
                "same_group_rematch": False,
            })
            number += 1
    return {"matches": matches, "next_match_number": number}

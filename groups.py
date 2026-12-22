"""Balanced group allocation and group-related validation."""

import random


def allocate_groups(participants, group_count, random_seed):
    """Shuffle a copy of the participant records and distribute their IDs."""
    if not isinstance(participants, list) or not participants:
        raise ValueError("Participants must be a non-empty list.")
    if type(group_count) is not int or group_count < 1:
        raise ValueError("Group count must be a positive integer.")
    if group_count > len(participants):
        raise ValueError("There cannot be more groups than participants.")
    if type(random_seed) is not int:
        raise ValueError("Random seed must be an integer.")

    participant_ids = set()
    for participant in participants:
        if not isinstance(participant, dict):
            raise ValueError("Each participant must be a dictionary.")
        participant_id = participant.get("participant_id")
        if not isinstance(participant_id, str) or not participant_id.strip():
            raise ValueError("Participant IDs must be non-empty strings.")
        if participant_id in participant_ids:
            raise ValueError("Participant IDs must be unique.")
        participant_ids.add(participant_id)

    shuffled = list(participants)
    random.Random(random_seed).shuffle(shuffled)
    allocated = []
    for number in range(1, group_count + 1):
        allocated.append({"group_id": f"G{number:03d}", "participant_ids": []})
    for index, participant in enumerate(shuffled):
        allocated[index % group_count]["participant_ids"].append(
            participant["participant_id"]
        )
    return allocated


def validate_group_to_knockout(groups):
    """Validate group IDs and participant assignments for knockout qualification."""
    if not isinstance(groups, list) or len(groups) < 2:
        raise ValueError("Group knockout requires at least two groups.")
    group_ids = set()
    participant_ids = set()
    for group in groups:
        if not isinstance(group, dict):
            raise ValueError("Each group must be a dictionary.")
        group_id = group.get("group_id")
        if not isinstance(group_id, str) or not group_id.strip():
            raise ValueError("Group IDs must be non-empty strings.")
        if group_id in group_ids:
            raise ValueError("Group IDs must be unique.")
        group_ids.add(group_id)
        members = group.get("participant_ids")
        if not isinstance(members, list) or len(members) < 2:
            raise ValueError("Each group must have at least two participants.")
        for participant_id in members:
            if not isinstance(participant_id, str) or not participant_id.strip():
                raise ValueError("Participant IDs must be non-empty strings.")
            if participant_id in participant_ids:
                raise ValueError("Each participant must be assigned to only one group.")
            participant_ids.add(participant_id)

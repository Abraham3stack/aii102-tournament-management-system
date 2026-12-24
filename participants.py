"""Participant registration and unique-ID validation using basic data structures."""


def register_participant(participants, participant_id, name):
    """Return a new list with the validated participant appended."""
    validate_participants(participants)
    if not isinstance(participant_id, str) or not participant_id.strip():
        raise ValueError("Participant ID must be a non-empty string.")
    if not isinstance(name, str) or not name.strip():
        raise ValueError("Participant name must be a non-empty string.")
    clean_name = name.strip()
    for participant in participants:
        if participant["participant_id"] == participant_id:
            raise ValueError("Participant ID must be unique.")
        if participant["name"].casefold() == clean_name.casefold():
            raise ValueError("Participant name must be unique, ignoring case.")
    return participants + [{"participant_id": participant_id, "name": clean_name}]


def validate_participants(participants):
    """Validate participant records without changing them."""
    if not isinstance(participants, list):
        raise ValueError("Participants must be a list.")
    ids = set()
    names = set()
    for participant in participants:
        if not isinstance(participant, dict):
            raise ValueError("Each participant must be a dictionary.")
        participant_id = participant.get("participant_id")
        name = participant.get("name")
        if not isinstance(participant_id, str) or not participant_id.strip():
            raise ValueError("Participant ID must be a non-empty string.")
        if not isinstance(name, str) or not name or name != name.strip():
            raise ValueError("Participant name must be a trimmed non-empty string.")
        if participant_id in ids:
            raise ValueError("Participant ID must be unique.")
        normalized_name = name.casefold()
        if normalized_name in names:
            raise ValueError("Participant name must be unique, ignoring case.")
        ids.add(participant_id)
        names.add(normalized_name)

"""Participant registration and unique-ID validation using basic data structures."""


def _clean_text(value):
    """Safely converts a value to a string and trims whitespace."""
    if value is None:
        return ""
    return str(value).strip()


def register_participant(participants, participant_id, name):
    """
    Validates a single participant and adds them to the 'participants' list.
    Raises ValueError in the event of an invalid entry or a duplicate ID.
    """
    if not isinstance(participants, list):
        raise TypeError("Participants collection must be a list.")

    clean_id, clean_name = _validate_single_fields(participant_id, name)

    # Check for duplicate IDs (Case-insensitive: 't1' and 'T1' are considered the same)
    target_id = clean_id.lower()
    for existing in participants:
        if isinstance(existing, dict) and _clean_text(existing.get("id")).lower() == target_id:
            raise ValueError(f"Duplicate participant ID detected: '{clean_id}'.")

    new_participant = {
        "id": clean_id,
        "name": clean_name
    }
    participants.append(new_participant)
    return new_participant


def validate_participants(participants):
    """
    Validates a list of participants, ensuring each has a unique ID and valid fields.
    Raises ValueError for any invalid entries or duplicates.
    """
    if not isinstance(participants, list):
        raise ValueError("Participants data must be a list.")

    if len(participants) < 2:
        raise ValueError("At least 2 participants are required for a tournament.")

    seen_ids = set()

    for index, item in enumerate(participants):
        if not isinstance(item, dict):
            raise ValueError(f"Participant at index {index} must be a dictionary.")

        if "id" not in item or "name" not in item:
            raise ValueError(f"Participant at index {index} is missing 'id' or 'name'.")

        clean_id, _ = _validate_single_fields(item["id"], item["name"])
        normalized_id = clean_id.lower()

        if normalized_id in seen_ids:
            raise ValueError(f"Duplicate participant ID found in list: '{clean_id}'.")

        seen_ids.add(normalized_id)

    return True


def _validate_single_fields(participant_id, name):
    """Helper function to validate the ID and name format of a single participant."""
    clean_id = _clean_text(participant_id)
    clean_name = _clean_text(name)

    if not clean_id:
        raise ValueError("Participant ID cannot be empty.")

    if " " in clean_id:
        raise ValueError(f"Participant ID cannot contain spaces: '{clean_id}'.")

    if not clean_name:
        raise ValueError("Participant name cannot be empty.")

    return clean_id, clean_name


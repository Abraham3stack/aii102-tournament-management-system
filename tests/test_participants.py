"""Participant checks; run with PYTHONPATH=. python3 -B tests/test_participants.py."""

from copy import deepcopy

import participants


def expect_value_error(function, *args):
    try:
        function(*args)
    except ValueError:
        return
    raise AssertionError("Expected ValueError.")


def test_registration_returns_new_list_and_preserves_opaque_ids():
    original = [{"participant_id": "Team A", "name": "Alpha"}]
    saved = deepcopy(original)
    result = participants.register_participant(original, "team a", "  Beta  ")
    assert original == saved
    assert result == [
        {"participant_id": "Team A", "name": "Alpha"},
        {"participant_id": "team a", "name": "Beta"},
    ]
    assert result is not original
    assert participants.validate_participants(result) is None


def test_registration_rejects_invalid_or_duplicate_fields():
    existing = [{"participant_id": "A", "name": "Straße"}]
    for participant_id, name in [
        ("", "Beta"), ("  ", "Beta"), (5, "Beta"), ("A", "Beta"),
        ("B", ""), ("B", "  "), ("B", None), ("B", " STRASSE "),
    ]:
        expect_value_error(participants.register_participant, existing, participant_id, name)
    assert existing == [{"participant_id": "A", "name": "Straße"}]


def test_validate_rejects_malformed_records_without_mutation():
    invalid_lists = [
        None, {}, [None], [{}], [{"participant_id": None, "name": "A"}],
        [{"participant_id": "A", "name": 1}],
        [{"participant_id": "A", "name": " A "}],
        [{"participant_id": "A", "name": "A"}, {"participant_id": "A", "name": "B"}],
        [{"participant_id": "A", "name": "Alpha"}, {"participant_id": "B", "name": "ALPHA"}],
    ]
    for records in invalid_lists:
        saved = deepcopy(records)
        expect_value_error(participants.validate_participants, records)
        assert records == saved
    assert participants.validate_participants([]) is None
    expect_value_error(participants.register_participant, [{}], "A", "Alpha")


if __name__ == "__main__":
    tests = [
        test_registration_returns_new_list_and_preserves_opaque_ids,
        test_registration_rejects_invalid_or_duplicate_fields,
        test_validate_rejects_malformed_records_without_mutation,
    ]
    for test in tests:
        test()
    print(f"{len(tests)} participant checks passed.")

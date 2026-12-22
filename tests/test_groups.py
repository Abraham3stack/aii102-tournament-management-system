"""Group checks; run with PYTHONPATH=. python3 -B tests/test_groups.py."""

import random
from copy import deepcopy

import groups


def expect_value_error(function, *args):
    try:
        function(*args)
    except ValueError:
        return
    raise AssertionError("Expected ValueError.")


def records(count):
    return [
        {"participant_id": f"P{number}", "name": f"Team {number}"}
        for number in range(count)
    ]


def test_seeded_balanced_allocation_preserves_inputs_and_global_rng():
    entrants = records(7)
    original = deepcopy(entrants)
    random_state = random.getstate()
    allocated = groups.allocate_groups(entrants, 3, 42)
    assert random.getstate() == random_state
    assert entrants == original
    assert allocated == groups.allocate_groups(entrants, 3, 42)
    shuffled = list(entrants)
    random.Random(42).shuffle(shuffled)
    assert allocated == [
        {
            "group_id": f"G{index + 1:03d}",
            "participant_ids": [item["participant_id"] for item in shuffled[index::3]],
        }
        for index in range(3)
    ]
    assert [len(group["participant_ids"]) for group in allocated] == [3, 2, 2]
    assert groups.validate_group_to_knockout(allocated) is None


def test_allocation_boundaries_and_opaque_ids():
    entrants = [
        {"participant_id": "Team A", "name": "Alpha"},
        {"participant_id": "team a", "name": "Beta"},
    ]
    allocated = groups.allocate_groups(entrants, 2, -1)
    assert [group["group_id"] for group in allocated] == ["G001", "G002"]
    assert sorted(group["participant_ids"][0] for group in allocated) == ["Team A", "team a"]
    assert len(groups.allocate_groups(entrants, 1, 0)[0]["participant_ids"]) == 2
    large = groups.allocate_groups(records(1000), 1000, 0)
    assert large[-1]["group_id"] == "G1000"


def test_reject_invalid_allocations():
    good = records(2)
    for entrants, count, seed in [
        (None, 1, 1), ([], 1, 1), ([None], 1, 1), ([{}], 1, 1),
        ([{"participant_id": ""}], 1, 1),
        ([{"participant_id": 1}], 1, 1),
        ([good[0], good[0]], 2, 1),
        (good, 0, 1), (good, True, 1), (good, 3, 1),
        (good, 1, None), (good, 1, True),
    ]:
        expect_value_error(groups.allocate_groups, entrants, count, seed)


def test_reject_malformed_or_duplicate_group_assignments():
    valid = [
        {"group_id": "G001", "participant_ids": ["A", "B"]},
        {"group_id": "G002", "participant_ids": ["C", "D"]},
    ]
    original = deepcopy(valid)
    assert groups.validate_group_to_knockout(valid) is None
    assert valid == original
    invalid = [
        None, [], [valid[0]], [valid[0], None],
        [valid[0], {"group_id": "G001", "participant_ids": ["C", "D"]}],
        [valid[0], {"group_id": "", "participant_ids": ["C", "D"]}],
        [valid[0], {"group_id": "G002", "participant_ids": ["C"]}],
        [valid[0], {"group_id": "G002", "participant_ids": ["C", ""]}],
        [valid[0], {"group_id": "G002", "participant_ids": ["C", None]}],
        [valid[0], {"group_id": "G002", "participant_ids": ["C", "A"]}],
        [valid[0], {"group_id": "G002", "participant_ids": ["C", "C"]}],
    ]
    for value in invalid:
        saved = deepcopy(value)
        expect_value_error(groups.validate_group_to_knockout, value)
        assert value == saved


if __name__ == "__main__":
    tests = [
        test_seeded_balanced_allocation_preserves_inputs_and_global_rng,
        test_allocation_boundaries_and_opaque_ids,
        test_reject_invalid_allocations,
        test_reject_malformed_or_duplicate_group_assignments,
    ]
    for test in tests:
        test()
    print(f"{len(tests)} group checks passed.")

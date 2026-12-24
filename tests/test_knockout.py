"""Knockout checks; run with PYTHONPATH=. python3 -B tests/test_knockout.py."""

import random
from copy import deepcopy

import knockout


def qualifiers(count):
    return [
        {"participant_id": f"P{number:03d}", "group_id": None, "group_rank": None}
        for number in range(1, count + 1)
    ]


def group_qualifier(participant_id, group_id, rank):
    return {"participant_id": participant_id, "group_id": group_id, "group_rank": rank}


def result(match, winner, drawn=False):
    first, second = match["participant_ids"]
    scores = {first: 1, second: 1} if drawn else {
        first: 2 if winner == first else 0,
        second: 2 if winner == second else 0,
    }
    return {
        "result_id": "R001",
        "match_id": match["match_id"],
        "scores": scores,
        "winner_id": winner,
        "tie_break_method": "manual_selection" if drawn else None,
    }


def expect_value_error(function, *args):
    try:
        function(*args)
    except ValueError:
        return
    raise AssertionError("Expected ValueError")


def test_seeded_input_order_and_byes():
    entrants = qualifiers(5)
    random.Random(123).shuffle(entrants)
    original = deepcopy(entrants)
    created = knockout.create_bracket(entrants, "knockout", 7)
    round_one = created["bracket"]["rounds"][0]
    assert entrants == original
    assert [bye["participant_id"] for bye in round_one["bye_advances"]] == [
        item["participant_id"] for item in entrants[:3]
    ]
    assert round_one["bye_advances"][0]["round_number"] == 1
    assert created["ready_matches"][0]["participant_ids"] == [
        item["participant_id"] for item in entrants[3:]
    ]
    assert created["ready_matches"][0]["match_id"] == "M007"
    assert created["next_match_number"] == 8
    assert created == knockout.create_bracket(original, "knockout", 7)


def test_pure_knockout_progression_and_champion():
    created = knockout.create_bracket(qualifiers(5), "knockout", 1)
    opening = created["ready_matches"][0]
    advanced = knockout.advance_bracket(
        created["bracket"], {"M001": result(opening, "P004")}, 2
    )
    assert len(created["bracket"]["rounds"]) == 1
    matches = advanced["ready_matches"]
    assert [item["participant_ids"] for item in matches] == [
        ["P001", "P002"], ["P003", "P004"]
    ]
    assert all(item["depends_on"] == ["M001"] for item in matches)
    outcomes = {
        item["match_id"]: result(item, item["participant_ids"][0])
        for item in matches
    }
    final = knockout.advance_bracket(advanced["bracket"], outcomes, 4)
    assert final["ready_matches"][0]["participant_ids"] == ["P001", "P003"]
    assert final["ready_matches"][0]["depends_on"] == ["M002", "M003"]
    final_match = final["ready_matches"][0]
    finished = knockout.advance_bracket(
        final["bracket"], {"M004": result(final_match, "P003")}, 5
    )
    assert finished["champion_id"] == "P003"
    assert finished["bracket"]["champion_id"] == "P003"
    assert finished["ready_matches"] == []
    assert finished["next_match_number"] == 5


def test_two_entrant_final():
    created = knockout.create_bracket(qualifiers(2), "knockout", 1)
    final_match = created["ready_matches"][0]
    finished = knockout.advance_bracket(
        created["bracket"], {"M001": result(final_match, "P002")}, 2
    )
    assert finished["champion_id"] == "P002"


def test_pure_knockout_sizes_two_through_thirty_two():
    for count in range(2, 33):
        created = knockout.create_bracket(qualifiers(count), "knockout", 1)
        next_number = created["next_match_number"]
        bracket = created["bracket"]
        total_matches = 0
        while bracket["champion_id"] is None:
            matches = bracket["rounds"][-1]["matches"]
            total_matches += len(matches)
            outcomes = {
                item["match_id"]: result(item, item["participant_ids"][0])
                for item in matches
            }
            advanced = knockout.advance_bracket(bracket, outcomes, next_number)
            bracket = advanced["bracket"]
            next_number = advanced["next_match_number"]
        assert total_matches == count - 1
        assert next_number == count


def test_group_pairings_bye_and_rematch_flag():
    entrants = [
        group_qualifier("A1", "G001", 1), group_qualifier("B2", "G002", 2),
        group_qualifier("B1", "G002", 1), group_qualifier("C2", "G003", 2),
        group_qualifier("C1", "G003", 1), group_qualifier("A2", "G001", 2),
    ]
    created = knockout.create_bracket(entrants, "group_to_knockout", 10, ["M001"])
    matches = created["ready_matches"]
    assert [match["participant_ids"] for match in matches] == [
        ["A1", "B2"], ["B1", "C2"], ["C1", "A2"]
    ]
    assert all(match["depends_on"] == ["M001"] for match in matches)
    outcomes = {
        matches[0]["match_id"]: result(matches[0], "A1"),
        matches[1]["match_id"]: result(matches[1], "B1"),
        matches[2]["match_id"]: result(matches[2], "A2"),
    }
    advanced = knockout.advance_bracket(created["bracket"], outcomes, 13)
    assert advanced["ready_matches"][0]["participant_ids"] == ["A1", "B1"]
    assert advanced["bracket"]["rounds"][-1]["bye_advances"] == [
        {"participant_id": "A2", "round_number": 2}
    ]
    semifinal = advanced["ready_matches"][0]
    final = knockout.advance_bracket(
        advanced["bracket"], {"M013": result(semifinal, "A1")}, 14
    )
    assert final["ready_matches"][0]["participant_ids"] == ["A2", "A1"]
    assert final["ready_matches"][0]["same_group_rematch"] is True


def test_group_round_prefers_a_different_group():
    entrants = [
        group_qualifier("A1", "G001", 1), group_qualifier("B2", "G002", 2),
        group_qualifier("A2", "G001", 2), group_qualifier("B1", "G002", 1),
        group_qualifier("C1", "G003", 1), group_qualifier("D2", "G004", 2),
        group_qualifier("D1", "G004", 1), group_qualifier("C2", "G003", 2),
    ]
    created = knockout.create_bracket(entrants, "group_to_knockout", 1)
    winners = ["A1", "A2", "C1", "D1"]
    outcomes = {}
    for match, winner in zip(created["ready_matches"], winners):
        outcomes[match["match_id"]] = result(match, winner)
    advanced = knockout.advance_bracket(created["bracket"], outcomes, 5)
    assert [item["participant_ids"] for item in advanced["ready_matches"]] == [
        ["A1", "C1"], ["A2", "D1"]
    ]
    assert all(not item["same_group_rematch"] for item in advanced["ready_matches"])


def test_manual_and_seeded_random_draws():
    tied = {
        "result_id": "R001", "match_id": "M001",
        "scores": {"P001": 2, "P002": 2}, "winner_id": None,
        "tie_break_method": None,
    }
    original = deepcopy(tied)
    manual = knockout.resolve_manual_draw(tied, "P002")
    assert manual["winner_id"] == "P002"
    assert manual["tie_break_method"] == "manual_selection"
    random_result = knockout.resolve_random_draw(tied, random.Random(7))
    assert random_result["winner_id"] == random.Random(7).choice(["P001", "P002"])
    assert random_result["tie_break_method"] == "seeded_random"
    assert tied == original
    bracket = knockout.create_bracket(qualifiers(2), "knockout", 1)["bracket"]
    for resolved in (manual, random_result):
        finished = knockout.advance_bracket(bracket, {"M001": resolved}, 2)
        assert finished["champion_id"] == resolved["winner_id"]
    expect_value_error(knockout.resolve_manual_draw, tied, "P003")
    not_drawn = dict(tied, scores={"P001": 1, "P002": 0})
    expect_value_error(knockout.resolve_manual_draw, not_drawn, "P001")
    expect_value_error(knockout.resolve_random_draw, not_drawn, random.Random(7))


def test_invalid_results_and_missing_results():
    created = knockout.create_bracket(qualifiers(4), "knockout", 1)
    first = created["ready_matches"][0]
    expect_value_error(knockout.advance_bracket, created["bracket"], {}, 3)
    outcomes = {
        item["match_id"]: result(item, item["participant_ids"][0])
        for item in created["ready_matches"]
    }
    outcomes["M001"]["winner_id"] = "P999"
    expect_value_error(knockout.advance_bracket, created["bracket"], outcomes, 3)
    outcomes["M001"] = result(first, "P001", drawn=True)
    outcomes["M001"]["tie_break_method"] = None
    expect_value_error(knockout.advance_bracket, created["bracket"], outcomes, 3)
    outcomes["M001"] = result(first, "P002")
    outcomes["M001"]["winner_id"] = "P001"
    expect_value_error(knockout.advance_bracket, created["bracket"], outcomes, 3)
    outcomes["M001"] = result(first, "P001")
    expect_value_error(knockout.advance_bracket, created["bracket"], outcomes, 1)


def test_invalid_bracket_inputs():
    expect_value_error(knockout.create_bracket, qualifiers(1), "knockout", 1)
    entrants = qualifiers(2)
    entrants[1]["participant_id"] = entrants[0]["participant_id"]
    expect_value_error(knockout.create_bracket, entrants, "knockout", 1)
    expect_value_error(knockout.create_bracket, qualifiers(2), "league", 1)
    expect_value_error(knockout.create_bracket, qualifiers(2), "knockout", 0)


def test_knockout_match_ids_do_not_reuse_prerequisites():
    entrants = [
        group_qualifier("A1", "G001", 1), group_qualifier("B2", "G002", 2),
        group_qualifier("B1", "G002", 1), group_qualifier("A2", "G001", 2),
    ]
    expect_value_error(
        knockout.create_bracket, entrants, "group_to_knockout", 2, ["M001", "M003"]
    )
    created = knockout.create_bracket(
        entrants, "group_to_knockout", 4, ["M001", "M002"]
    )
    outcomes = {
        item["match_id"]: result(item, item["participant_ids"][0])
        for item in created["ready_matches"]
    }
    expect_value_error(knockout.advance_bracket, created["bracket"], outcomes, 2)


def test_incomplete_round_cannot_declare_champion():
    bracket = knockout.create_bracket(qualifiers(4), "knockout", 1)["bracket"]
    bracket["rounds"][0]["matches"].pop()
    remaining = bracket["rounds"][0]["matches"][0]
    outcomes = {remaining["match_id"]: result(remaining, "P001")}
    expect_value_error(knockout.advance_bracket, bracket, outcomes, 3)


if __name__ == "__main__":
    tests = [
        test_seeded_input_order_and_byes,
        test_pure_knockout_progression_and_champion,
        test_two_entrant_final,
        test_pure_knockout_sizes_two_through_thirty_two,
        test_group_pairings_bye_and_rematch_flag,
        test_group_round_prefers_a_different_group,
        test_manual_and_seeded_random_draws,
        test_invalid_results_and_missing_results,
        test_invalid_bracket_inputs,
        test_knockout_match_ids_do_not_reuse_prerequisites,
        test_incomplete_round_cannot_declare_champion,
    ]
    for test in tests:
        test()
    print(f"{len(tests)} knockout checks passed.")

"""Format checks; run with PYTHONPATH=. python3 -B tests/test_tournament_formats.py."""

import random
from copy import deepcopy
from unittest.mock import patch

import knockout
import tournament_formats


def participants(count):
    return [
        {"participant_id": f"P{number:03d}", "name": f"Team {number}"}
        for number in range(1, count + 1)
    ]


def config(format_name):
    return {
        "format": format_name, "group_count": 2, "random_seed": 13,
        "result_mode": "manual", "horizon_slots": 12,
        "minimum_rest_minutes": 60,
    }


def standings(group_id, ids):
    return {
        "group_id": group_id,
        "standings": [
            {"participant_id": participant_id, "played": len(ids) - 1, "rank": rank}
            for rank, participant_id in enumerate(ids, 1)
        ],
    }


def expect_value_error(function, *args):
    try:
        function(*args)
    except ValueError:
        return
    raise AssertionError("Expected ValueError")


def test_config_defaults_and_invalid_values():
    original = config("league")
    saved = deepcopy(original)
    venues = [{"venue_id": "V001", "name": "Court", "available_slots": [0, 1]}]
    validated = tournament_formats.validate_tournament_config(
        original, participants(4), venues
    )
    assert original == saved
    assert validated["random_score_min"] == 0
    assert validated["random_score_max"] == 5
    assert validated["slot_duration_minutes"] == 60
    assert validated["match_duration_minutes"] == 60
    for key, value in [
        ("format", "bad"), ("group_count", 0), ("random_seed", True),
        ("minimum_rest_minutes", -1), ("horizon_slots", 0),
        ("random_score_max", -1), ("result_mode", "bad"),
    ]:
        invalid = dict(original, **{key: value})
        expect_value_error(
            tournament_formats.validate_tournament_config, invalid, participants(4), venues
        )
    expect_value_error(
        tournament_formats.validate_tournament_config,
        config("group_to_knockout"), participants(3), venues,
    )
    bad_venues = [{"venue_id": "V001", "name": "Court", "available_slots": [1, 1]}]
    expect_value_error(
        tournament_formats.validate_tournament_config, original, participants(4), bad_venues
    )


def test_league_passes_ids_directly_to_fixture_generator():
    expected = {"matches": [{"match_id": "M005"}], "next_match_number": 6}
    with patch("fixtures.generate_round_robin_fixtures", return_value=expected) as generate:
        result = tournament_formats.build_tournament(
            participants(3), config("league"), first_match_number=5
        )
    generate.assert_called_once_with(["P001", "P002", "P003"], 5)
    assert result == {
        "format": "league", "matches": expected["matches"],
        "bracket": None, "next_match_number": 6,
    }


def test_pure_knockout_seed_and_bye_progression():
    entrants = participants(5)
    original = deepcopy(entrants)
    result = tournament_formats.build_tournament(entrants, config("knockout"))
    shuffled = deepcopy(entrants)
    random.Random(13).shuffle(shuffled)
    assert entrants == original
    assert [item["participant_id"] for item in result["bracket"]["rounds"][0]["bye_advances"]] == [
        item["participant_id"] for item in shuffled[:3]
    ]
    assert result["matches"][0]["participant_ids"] == [
        item["participant_id"] for item in shuffled[3:]
    ]
    assert len(result["matches"]) == 1
    match = result["matches"][0]
    first, second = match["participant_ids"]
    outcomes = {
        match["match_id"]: {
            "match_id": match["match_id"], "scores": {first: 1, second: 0},
            "winner_id": first, "tie_break_method": None,
        }
    }
    advanced = knockout.advance_bracket(result["bracket"], outcomes, result["next_match_number"])
    assert len(advanced["ready_matches"]) == 2
    assert advanced["ready_matches"][1]["participant_ids"][-1] == first


def test_group_fixtures_in_order_and_continuous_ids():
    groups = [
        {"group_id": "G001", "participant_ids": ["P001", "P002"]},
        {"group_id": "G002", "participant_ids": ["P003", "P004"]},
    ]
    first = {"matches": [{"match_id": "M010"}], "next_match_number": 11}
    second = {"matches": [{"match_id": "M011"}], "next_match_number": 12}
    with patch("groups.validate_group_to_knockout") as validate:
        with patch("fixtures.generate_round_robin_fixtures", side_effect=[first, second]) as generate:
            result = tournament_formats.build_tournament(
                participants(4), config("group_to_knockout"), groups, 10
            )
    validate.assert_called_once_with(groups)
    assert generate.call_args_list[0].args == (groups[0]["participant_ids"], 10, "G001")
    assert generate.call_args_list[1].args == (groups[1]["participant_ids"], 11, "G002")
    assert result["matches"] == first["matches"] + second["matches"]
    assert result["bracket"] is None
    assert result["next_match_number"] == 12


def test_two_and_three_group_qualifier_order():
    data = [
        standings("G001", ["A1", "A2"]),
        standings("G002", ["B1", "B2"]),
        standings("G003", ["C1", "C2"]),
    ]
    for count, completed, expected in [
        (2, ["M001", "M002"], [["A1", "B2"], ["B1", "A2"]]),
        (3, ["M001", "M002", "M003"], [["A1", "B2"], ["B1", "C2"], ["C1", "A2"]]),
    ]:
        with patch("rankings.select_top_two", side_effect=lambda rows: [
            rows[0]["participant_id"], rows[1]["participant_id"]
        ]):
            prepared = tournament_formats.prepare_group_knockout_stage(data[:count], completed, 10)
        assert [match["participant_ids"] for match in prepared["ready_matches"]] == expected
        assert all(match["depends_on"] == completed for match in prepared["ready_matches"])
        if count == 3:
            results = {}
            for match in prepared["ready_matches"]:
                first, second = match["participant_ids"]
                results[match["match_id"]] = {
                    "match_id": match["match_id"], "scores": {first: 1, second: 0},
                    "winner_id": first, "tie_break_method": None,
                }
            advanced = knockout.advance_bracket(
                prepared["bracket"], results, prepared["next_match_number"]
            )
            assert len(advanced["ready_matches"]) == 1
            assert advanced["bracket"]["rounds"][-1]["bye_advances"] == [
                {"participant_id": "C1", "round_number": 2}
            ]


def test_invalid_groups_and_incomplete_results():
    records = participants(4)
    settings = config("group_to_knockout")
    invalid_groups = [
        {"group_id": "G001", "participant_ids": ["P001", "P002"]},
        {"group_id": "G002", "participant_ids": ["P002", "P003"]},
    ]
    with patch("groups.validate_group_to_knockout"):
        expect_value_error(tournament_formats.build_tournament, records, settings, invalid_groups)
    data = [standings("G001", ["A1", "A2"]), standings("G002", ["B1", "B2"])]
    with patch("rankings.select_top_two", side_effect=lambda rows: [
        rows[0]["participant_id"], rows[1]["participant_id"]
    ]):
        expect_value_error(tournament_formats.prepare_group_knockout_stage, data, ["M001"], 3)
        incomplete = deepcopy(data)
        incomplete[0]["standings"][0]["played"] = 0
        expect_value_error(
            tournament_formats.prepare_group_knockout_stage, incomplete, ["M001", "M002"], 3
        )
        expect_value_error(
            tournament_formats.prepare_group_knockout_stage, data, ["M001", "M001"], 3
        )
    expect_value_error(
        tournament_formats.build_tournament, records, dict(config("league"), format="bad")
    )
    expect_value_error(
        tournament_formats.build_tournament,
        records, dict(config("league"), random_seed=True),
    )


def test_uneven_complete_groups_require_all_matches():
    data = [
        standings("G001", ["A1", "A2", "A3"]),
        standings("G002", ["B1", "B2"]),
    ]
    with patch("rankings.select_top_two", side_effect=lambda rows: [
        rows[0]["participant_id"], rows[1]["participant_id"]
    ]):
        expect_value_error(
            tournament_formats.prepare_group_knockout_stage,
            data, ["M001", "M002", "M003"], 5,
        )
        prepared = tournament_formats.prepare_group_knockout_stage(
            data, ["M001", "M002", "M003", "M004"], 5
        )
    assert [match["participant_ids"] for match in prepared["ready_matches"]] == [
        ["A1", "B2"], ["B1", "A2"]
    ]


if __name__ == "__main__":
    tests = [
        test_config_defaults_and_invalid_values,
        test_league_passes_ids_directly_to_fixture_generator,
        test_pure_knockout_seed_and_bye_progression,
        test_group_fixtures_in_order_and_continuous_ids,
        test_two_and_three_group_qualifier_order,
        test_invalid_groups_and_incomplete_results,
        test_uneven_complete_groups_require_all_matches,
    ]
    for test in tests:
        test()
    print(f"{len(tests)} tournament format checks passed.")

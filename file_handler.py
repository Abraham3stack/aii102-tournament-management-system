"""Read and write tournament data without calculating tournament results."""

import csv
import errno
import io
import json
import os
import shutil
import stat
import tempfile


_STANDING_FIELDS = (
    "participant_id", "played", "wins", "draws", "losses", "scores_for",
    "scores_against", "score_difference", "points", "rank",
)
_SCHEDULE_FIELDS = (
    "match_id", "participant_a", "participant_b", "stage", "group_id",
    "venue_id", "slot", "status",
)


def _valid_id(value):
    return isinstance(value, str) and bool(value.strip())


def _matches_by_id(matches):
    if not isinstance(matches, list):
        raise ValueError("Matches must be a list.")
    indexed = {}
    for match in matches:
        if not isinstance(match, dict) or not _valid_id(match.get("match_id")):
            raise ValueError("Each match must have a valid ID.")
        match_id = match["match_id"]
        players = match.get("participant_ids")
        if (not isinstance(players, list) or len(players) != 2
                or any(player is not None and not _valid_id(player) for player in players)
                or (players[0] is not None and players[0] == players[1])):
            raise ValueError("Each match must have two distinct participant slots.")
        if match_id in indexed:
            raise ValueError("Match IDs must be unique.")
        if match.get("stage") not in ("league", "group", "knockout"):
            raise ValueError("Each match must have a valid stage.")
        group_id = match.get("group_id")
        if group_id is not None and not _valid_id(group_id):
            raise ValueError("Group IDs must be non-empty strings or None.")
        indexed[match_id] = match
    return indexed


def _check_destination(path):
    if os.path.lexists(path):
        raise FileExistsError(errno.EEXIST, os.strerror(errno.EEXIST), path)


def _discard_created(path, descriptor):
    owned = False
    try:
        try:
            owned = os.path.samestat(
                os.fstat(descriptor), os.stat(path, follow_symlinks=False)
            )
        except FileNotFoundError:
            pass
    finally:
        os.close(descriptor)
    if owned:
        try:
            os.unlink(path)
        except FileNotFoundError:
            pass


def _publish_file(source, destination):
    """Copy to a newly created destination and retain its descriptor for rollback."""
    descriptor = None
    complete = False
    try:
        with open(source, "rb") as source_file:
            flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
            descriptor = os.open(destination, flags, 0o600)
            with os.fdopen(descriptor, "wb", closefd=False) as destination_file:
                shutil.copyfileobj(source_file, destination_file)
        complete = True
        return descriptor
    finally:
        if descriptor is not None and not complete:
            _discard_created(destination, descriptor)


def _write_file(filename, content, output_directory):
    path = os.path.join(output_directory, filename)
    _check_destination(path)
    descriptor, temporary_path = tempfile.mkstemp(prefix=".tournament-", dir=output_directory)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="") as file:
            file.write(content)
        published = _publish_file(temporary_path, path)
        os.close(published)
    finally:
        os.unlink(temporary_path)
    return path


def _write_json(filename, data, output_directory):
    try:
        content = json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False)
    except (TypeError, ValueError) as error:
        raise ValueError("Data must be JSON serializable.") from error
    return _write_file(filename, content + "\n", output_directory)


def _write_csv(filename, fields, rows, output_directory):
    with io.StringIO(newline="") as buffer:
        writer = csv.DictWriter(buffer, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
        content = buffer.getvalue()
    return _write_file(filename, content, output_directory)


def load_tournament_input(path):
    """Load the documented tournament input dictionary from UTF-8 JSON."""
    with open(path, encoding="utf-8") as file:
        data = json.load(file)
    if (not isinstance(data, dict) or not isinstance(data.get("participants"), list)
            or not isinstance(data.get("venue_details"), list)
            or not isinstance(data.get("config"), dict)):
        raise ValueError("Input must contain participants, venue_details, and config.")
    return data


def export_match_results(matches, results_by_match, output_directory="outputs"):
    """Write supplied match-result records as JSON keyed by match ID."""
    indexed = _matches_by_id(matches)
    if not isinstance(results_by_match, dict):
        raise ValueError("Results must be keyed by match ID.")
    result_ids = set()
    for match_id, result in results_by_match.items():
        if match_id not in indexed or not isinstance(result, dict):
            raise ValueError("Each result must reference a known match.")
        if result.get("match_id") != match_id or not _valid_id(result.get("result_id")):
            raise ValueError("Each result must have matching match and valid result IDs.")
        result_id = result["result_id"]
        if result_id in result_ids:
            raise ValueError("Result IDs must be unique.")
        result_ids.add(result_id)
        players = indexed[match_id]["participant_ids"]
        scores = result.get("scores")
        if (None in players or not isinstance(scores, dict)
                or set(scores) != set(players)
                or any(type(score) is not int or score < 0 for score in scores.values())):
            raise ValueError("Result scores must match the two participants.")
        if ("winner_id" not in result or result["winner_id"] not in (None, *players)
                or "tie_break_method" not in result
                or (result["tie_break_method"] is not None
                    and not _valid_id(result["tie_break_method"]))):
            raise ValueError("Each result must have a valid winner and tie-break method.")
    return _write_json("match-results.json", results_by_match, output_directory)


def export_standings_csv(standings, output_directory="outputs"):
    """Write supplied standings in the approved CSV column order."""
    if not isinstance(standings, list):
        raise ValueError("Standings must be a list.")
    rows = []
    seen = set()
    for standing in standings:
        if not isinstance(standing, dict) or not _valid_id(standing.get("participant_id")):
            raise ValueError("Each standing must have a participant ID.")
        participant_id = standing["participant_id"]
        if participant_id in seen:
            raise ValueError("Standing participant IDs must be unique.")
        seen.add(participant_id)
        for field in _STANDING_FIELDS[1:]:
            value = standing.get(field)
            if type(value) is not int or (field != "score_difference" and value < 0):
                raise ValueError(f"Standing {field} must be a valid integer.")
            if field == "rank" and value < 1:
                raise ValueError("Standing rank must be positive.")
        rows.append({field: standing[field] for field in _STANDING_FIELDS})
    return _write_csv("final-standings.csv", _STANDING_FIELDS, rows, output_directory)


def export_schedule_csv(schedule, matches, output_directory="outputs"):
    """Write all scheduled, unscheduled, and deferred matches as CSV."""
    indexed = _matches_by_id(matches)
    if not isinstance(schedule, dict):
        raise ValueError("Schedule must be a dictionary.")
    for key in ("assignments", "unscheduled_match_ids", "deferred_match_ids"):
        if not isinstance(schedule.get(key), list):
            raise ValueError("Schedule must contain assignment and status lists.")
    statuses = {}
    for assignment in schedule["assignments"]:
        if not isinstance(assignment, dict):
            raise ValueError("Each assignment must be a dictionary.")
        match_id = assignment.get("match_id")
        if not _valid_id(match_id) or match_id not in indexed or match_id in statuses:
            raise ValueError("Assignments must reference distinct known matches.")
        if not _valid_id(assignment.get("venue_id")):
            raise ValueError("Assignments must have a venue ID.")
        if type(assignment.get("slot")) is not int or assignment["slot"] < 0:
            raise ValueError("Assignment slots must be non-negative integers.")
        if None in indexed[match_id]["participant_ids"]:
            raise ValueError("Scheduled matches must have two participants.")
        statuses[match_id] = ("scheduled", assignment["venue_id"], assignment["slot"])
    for key, status in (
        ("unscheduled_match_ids", "unscheduled"), ("deferred_match_ids", "deferred")
    ):
        for match_id in schedule[key]:
            if not _valid_id(match_id) or match_id not in indexed or match_id in statuses:
                raise ValueError("Schedule statuses must reference distinct known matches.")
            statuses[match_id] = (status, None, None)
    if set(statuses) != set(indexed):
        raise ValueError("Every match must have a schedule status.")
    rows = []
    for match_id, match in indexed.items():
        status, venue_id, slot = statuses[match_id]
        rows.append({
            "match_id": match_id, "participant_a": match["participant_ids"][0],
            "participant_b": match["participant_ids"][1], "stage": match["stage"],
            "group_id": match.get("group_id"), "venue_id": venue_id, "slot": slot,
            "status": status,
        })
    return _write_csv("match-schedule.csv", _SCHEDULE_FIELDS, rows, output_directory)


def export_elimination_stages(bracket, output_directory="outputs"):
    """Write the supplied bracket and champion as JSON."""
    if (not isinstance(bracket, dict)
            or bracket.get("format") not in ("knockout", "group_to_knockout")
            or not isinstance(bracket.get("participant_group_ids"), dict)
            or not isinstance(bracket.get("rounds"), list)
            or "champion_id" not in bracket
            or (bracket["champion_id"] is not None and not _valid_id(bracket["champion_id"]))):
        raise ValueError("Invalid knockout bracket.")
    for round_record in bracket["rounds"]:
        if (not isinstance(round_record, dict)
                or type(round_record.get("round_number")) is not int
                or round_record["round_number"] < 1
                or not isinstance(round_record.get("bye_advances"), list)):
            raise ValueError("Invalid knockout round.")
        _matches_by_id(round_record.get("matches"))
        for bye in round_record["bye_advances"]:
            if (not isinstance(bye, dict) or not _valid_id(bye.get("participant_id"))
                    or bye.get("round_number") != round_record["round_number"]):
                raise ValueError("Invalid bye advance.")
    return _write_json("elimination-stages.json", bracket, output_directory)


def export_tournament_summary(champion_id, metrics, output_directory="outputs"):
    """Write the supplied champion and metrics as JSON."""
    if champion_id is not None and not _valid_id(champion_id):
        raise ValueError("Champion ID must be a non-empty string or None.")
    if not isinstance(metrics, dict) or any(not isinstance(key, str) for key in metrics):
        raise ValueError("Metrics must be a dictionary with string keys.")
    return _write_json(
        "tournament-summary.json", {"champion_id": champion_id, "metrics": metrics},
        output_directory,
    )


def export_tournament_outputs(
    matches, results_by_match, schedule, format_name, standings, bracket,
    champion_id, metrics, output_directory="outputs"
):
    """Preflight, stage, and publish the complete set of tournament exports."""
    if format_name not in ("league", "knockout", "group_to_knockout"):
        raise ValueError("Unknown tournament format.")
    if not stat.S_ISDIR(os.stat(output_directory).st_mode):
        raise NotADirectoryError(errno.ENOTDIR, os.strerror(errno.ENOTDIR), output_directory)
    exports = [
        ("match-results.json", export_match_results, (matches, results_by_match)),
        ("match-schedule.csv", export_schedule_csv, (schedule, matches)),
    ]
    if format_name == "league":
        exports.append(("final-standings.csv", export_standings_csv, (standings,)))
    if bracket is not None:
        exports.append(("elimination-stages.json", export_elimination_stages, (bracket,)))
    exports.append(("tournament-summary.json", export_tournament_summary, (champion_id, metrics)))
    for filename, _, _ in exports:
        _check_destination(os.path.join(output_directory, filename))

    with tempfile.TemporaryDirectory(prefix=".tournament-", dir=output_directory) as staging:
        for _, writer, args in exports:
            writer(*args, staging)
        published = []
        complete = False
        try:
            for filename, _, _ in exports:
                source = os.path.join(staging, filename)
                destination = os.path.join(output_directory, filename)
                descriptor = _publish_file(source, destination)
                published.append((destination, descriptor))
            complete = True
        finally:
            cleanup_error = None
            for destination, descriptor in published:
                try:
                    if complete:
                        os.close(descriptor)
                    else:
                        _discard_created(destination, descriptor)
                except OSError as error:
                    if cleanup_error is None:
                        cleanup_error = error
            if cleanup_error is not None:
                raise cleanup_error

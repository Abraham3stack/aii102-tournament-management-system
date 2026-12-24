# Module Contracts and Integration Plan

**Status: proposed contracts for Abraham's final review.** This document does
not authorize implementation. Lecturer requirements are separated from
agreed design decisions and remaining open choices below.

## 1. What is required, agreed, and proposed

### Explicit lecturer requirements

The [assignment PDF](./Project3_Automated_Tournament_Management_System.pdf)
requires reading unique participant IDs, names, group count, and a random seed;
rejecting invalid inputs; balanced random groups; three
tournament formats; unique round-robin pairings; knockout byes and winner
progression; conflict-free finite-horizon scheduling with venue availability
and minimum rest; manual or seeded-random scores; the specified points and
ranking criteria; documented knockout draw resolution; displays, file
exports, and metrics; comparisons at 8/16/32 participants; and at least six
documented tests. Group-to-knockout must support two or more groups and reject
configurations with fewer than two groups or fewer than two participants per
group; its experiment uses two balanced groups. Rest statistics exclude
participants with fewer than two matches and report that exclusion.
The eight-participant worked example expects 12 group matches, two
semifinals, and one final (15 total); pure league expects 28 matches and pure
knockout 7.

The lecturer's [project-rules image](./project-rules.png) governs
team/project registration. It does not prescribe the software interfaces below.

### Agreed architecture and ownership

The existing [PROJECT_CONTEXT.md](../PROJECT_CONTEXT.md) defines the module
boundaries, interface-independent core, team responsibilities, Python 3 and
standard-library restrictions, no-OOP rule, and Git workflow. This document
preserves those decisions and the ownership assignments below. Modules remain
beginner-friendly functions over ordinary lists and dictionaries. Use
straightforward loops and conditionals, descriptive names, small functions,
and clear comments for important logic. Avoid OOP, custom objects, advanced
syntax, clever shortcuts, unnecessary abstractions, and unnecessary
dependencies. Correctness and lecturer compliance take priority over
simplicity.

| Owner | Modules/responsibilities |
| --- | --- |
| Abraham | `main.py`, `scheduling.py`, `knockout.py`, `tournament_formats.py`, `metrics.py`, `experiments.py`; overall integration |
| Member 1 | `participants.py` registration/validation; `input_handler.py` terminal input collection/basic parsing |
| Member 2 | `groups.py`, `fixtures.py` |
| Member 3 | `results.py`, `rankings.py` |
| Member 4 | `display.py`, `file_handler.py`, and testing coordination (including at least six documented tests with input, expected/actual results, and pass/fail status) |

The six lecturer-required scenarios are uneven groups, a bracket requiring
byes, tied league standings, tied knockout scores, limited venue availability,
and duplicate participant IDs.

### Proposed implementation contracts

All data schemas, field names, function names, parameters, and error-handling
conventions in the rest of this document are **proposals**, not lecturer
requirements. They are intended to give the team one consistent starting
point. Abraham should approve or amend them before implementation.

## 2. Decision status and source precedence

The lecturer's PDF is authoritative. The following table records how each of
the 15 recommendations is handled:

| # | Decision | Status |
| --- | --- | --- |
| 1 | String IDs and sequential formats | Apply string IDs `G001`, `M001`, `V001`, and `R001`. Participant IDs remain user-supplied because the PDF requires reading them. |
| 2 | Participant name validation | Trim names; reject empty names and case-insensitive duplicates. Validate user-supplied participant IDs as unique, non-empty strings. |
| 3 | Minimum participants | League and pure knockout require two participants. Group-to-knockout requires at least two groups and at least two participants per allocated group. |
| 4 | League flow | Generate league fixtures directly; do not allocate groups. |
| 5 | Deterministic IDs | Apply the per-entity sequences documented below; match numbering continues across tournament stages. |
| 6 | Ranking tie-breaks | Apply `scores_for - scores_against` and ascending participant ID as the final tie-break. |
| 7 | Groups and group-to-knockout | Shuffle participants with a dedicated seeded RNG, distribute in rotation, keep sizes balanced, advance the top two per group, and use the documented cross-group pairing. |
| 8 | Pure knockout and draws | Shuffle with the configured seed; give byes to the first shuffled participants, then pair the rest. Manual draws ask the user; random draws choose either participant with equal probability. Record tie-break method. |
| 9 | Random results | Generate each score independently with `rng.randint(min_score, max_score)`, inclusive and defaulting to `0`–`5`; reset the score RNG seed per format comparison. |
| 10 | Slots and rest | Apply sequential integer slots, 60-minute default slots and matches, and rest from previous match end to next match start. No participant-availability input. |
| 11 | Metrics | Apply the definitions in the metrics contract below, retaining the exclusion for participants with fewer than two played matches. |
| 12 | Scheduling | Apply deterministic first-fit in generated-match, earliest-slot, venue-ID order; respect availability, clashes, duration, and rest. First-fit failure does not prove no valid schedule exists. |
| 13 | Exports | Use descriptive files in `outputs/` by default, allow a custom output directory, and never overwrite an existing file. |
| 14 | Invalid input/infeasibility | Re-prompt invalid input with an explanation. Report partial schedules and unplaced matches; never score unscheduled matches. |
| 15 | Performance | Compare the required tournament metrics for 8, 16, and 32 participants; set no runtime threshold. |

The recommendations now specify group allocation, pure-knockout seeding,
randomization, scheduling order, and export paths. The lecturer's PDF remains
authoritative for participant IDs and all assignment requirements.

### Conflict with the lecturer's requirement

The PDF says to **read unique participant IDs**. Participant IDs therefore
remain user-entered and validated; `P001` is an example, not an automatically
generated value or required pattern. This preserves the lecturer's requirement.

The lecturer does not specify whether participant IDs must follow a particular
spelling. Their format remains unrestricted beyond being a non-empty, unique
string. The assignment requires collecting a group count and seed for each
tournament input; group allocation itself is used only for group-to-knockout.
The group count is therefore collected for league and pure knockout too, but
not used to create groups in those formats.

## 3. Shared data structures

Use the following plain dictionaries and lists consistently. IDs are strings
and are treated as opaque values by modules that do not create them.
Example names, scores, seeds, and horizons are illustrative. Defaults and ID
formats in this section are the agreed design decisions recorded above.

```text
participant = {
    "participant_id": "P001",
    "name": "Team A"
}

group = {
    "group_id": "G001",
    "participant_ids": ["P001", "P002"]
}

match = {
    "match_id": "M001",
    "participant_ids": ["P001", "P002"],
    "stage": "league",
    "group_id": None,
    "round_number": None,
    "depends_on": [],
    "same_group_rematch": False
}

venue = {
    "venue_id": "V001",
    "name": "Court 1",
    "available_slots": [0, 1, 2]
}

configuration = {
    "format": "league",
    "group_count": 2,
    "random_seed": 123,
    "result_mode": "manual",
    "random_score_min": 0,
    "random_score_max": 5,
    "horizon_slots": 12,
    "slot_duration_minutes": 60,
    "match_duration_minutes": 60,
    "minimum_rest_minutes": 60
}

# Results are keyed by match_id; each record also has a sequential result_id.
results = {
    "M001": {
        "result_id": "R001",
        "match_id": "M001",
        "scores": {"P001": 2, "P002": 1},
        "winner_id": "P001",
        "tie_break_method": None
    }
}

standing = {
    "participant_id": "P001",
    "played": 1,
    "wins": 1,
    "draws": 0,
    "losses": 0,
    "scores_for": 2,
    "scores_against": 1,
    "score_difference": 1,
    "points": 3,
    "rank": 1
}

group_standings = [
    {"group_id": "G001", "standings": [standing]}
]

schedule = {
    "assignments": [
        {"match_id": "M001", "venue_id": "V001", "slot": 0}
    ],
    "unscheduled_match_ids": [],
    "deferred_match_ids": []
}

bracket = {
    "format": "knockout",
    "participant_group_ids": {"P001": None, "P002": None},
    "rounds": [
        {
            "round_number": 1,
            "matches": [{
                "match_id": "M001",
                "participant_ids": ["P001", "P002"],
                "stage": "knockout",
                "group_id": None,
                "round_number": 1,
                "depends_on": [],
                "same_group_rematch": False
            }],
            "bye_advances": []
        }
    ],
    "champion_id": None
}
```

Conventions:

- A participant ID is read from input and stored as a string. `P001` is an
  example only, not a required pattern or automatically generated ID.
- Generated IDs are strings with a three-digit minimum, zero-padded sequence:
  `G001`, `M001`, `V001`, `R001`. After 999, continue as `G1000`, etc.
- Round numbers are integers starting at `1`; rounds do not receive separate
  IDs.
- `groups.py` assigns `G` IDs in returned group order. `main.py` assigns `V`
  IDs in venue input order.
- `tournament_formats.py` and `knockout.py` assign `M` IDs from the supplied
  first number and return the next number. `main.py` carries it across stages.
  Number group fixtures by group order then pairing order; number knockout
  matches by round then pairing order. Byes are not matches and consume no
  `M` ID.
- `results.py` assigns `R` IDs in generated match order after filtering to
  scheduled matches. Manual and random modes use that same order. Invalid
  score attempts consume no ID. A tie-break updates the same result record.
- Sequences for generated entities restart at `001` for each tournament run
  and remain unique within each entity type for that run.
- The result map is keyed by `match_id`; each value contains `result_id`.
- A playable match has two participant IDs. A bye is recorded under
  `bye_advances`, has no match or result ID, and is not counted as played.
- Each `bye_advances` entry records a `participant_id` and `round_number`.
- A bracket stores its format and a participant-to-group-ID map. Pure knockout
  entrants map to `None`; group-to-knockout qualifiers retain their original
  group ID so later rounds can avoid same-group rematches.
- A not-ready bracket match may have unresolved participant slots; it is not
  scheduled or scored until ready.
- `stage` is `"league"`, `"group"`, or `"knockout"`. League fixtures have no
  `group_id`; group fixtures identify their group.
- `depends_on` lists prerequisite match IDs. A knockout match is ready only
  when its participant slots are filled by results or byes.
- `same_group_rematch` flags an unavoidable same-group pairing in a
  group-to-knockout round.
- Slots are zero-based integers from `0` to `horizon_slots - 1`. Each venue's
  `available_slots` is a list of slots in which it is available. An assignment
  stores the match's start slot. Start time is
  `slot * slot_duration_minutes`; end time is start time plus
  `match_duration_minutes`. A slot is occupied when its time interval overlaps
  the match interval. The venue must be available for every occupied slot, the
  match must end by `horizon_slots * slot_duration_minutes`, and occupied
  venue intervals may not overlap.
- The configuration contains group count and seed as required by the PDF.
  Group allocation is performed only for group-to-knockout.
- The score range defaults to inclusive `0`–`5`; slot duration and match
  duration default to 60 minutes. Users may configure the score range and
  scheduling values.
- With 60-minute matches and slots, a 60-minute rest interval is one empty
  slot between matches.
- No default is proposed for group count, random seed, result mode, scheduling
  horizon, or minimum rest; these required inputs must be supplied.
- No individual participant-availability field is included.
- Group allocation, pure-knockout shuffling, and score generation use
  separate seeded RNG streams. Each starts from the configured seed so
  allocation and seeding do not consume random values intended for scores.

## 4. Function contracts by module

Signatures below use Python-like notation to make inputs and outputs clear;
they are specifications, not implemented code. `None` means the function
returns no value.

### `main.py` — application coordination

**Owner:** Abraham.

- `assign_venue_ids(venue_details: list) -> list` — add sequential string IDs
  `V001`, `V002`, etc. to venue details in input order; return canonical venue
  dictionaries. Reject missing names or malformed availability with
  `ValueError`.
- `run_application(output_directory: str = "outputs") -> None` — collect
  terminal input or load UTF-8 JSON, validate it, assign venue IDs, build the
  selected format, schedule matches, coordinate results and progression, then
  display and export results to the chosen directory.
- Before scoring, select only current-stage matches whose IDs occur in the
  accumulated `schedule["assignments"]` and do not already have results.
  Never create results for unscheduled or deferred matches.
- Depends on all modules; coordinates them but contains no tournament
  calculations. There are no calls from core modules back to `main.py`.
- Catch only expected input/validation/file errors at the application boundary,
  report them through `display.show_error`, and stop the affected run. Do not
  hide errors or return success-shaped empty data.

### `input_handler.py` — terminal input

**Owner:** Member 1.

- `collect_participant_record(participant_records: list) -> list` — prompt for a
  user-supplied participant ID and name; call
  `participants.register_participant`; return the updated participant list.
  If the ID or trimmed name is invalid or duplicated, show a simple
  explanation and re-prompt. This function does not generate participant IDs.
- `collect_tournament_input() -> dict` — collect participant records, format,
  group count, seed, result mode, raw venue details, horizon, slot/match
  duration, minimum rest, and optional random-score bounds. Prompt with
  defaults of `0` and `5` for score bounds and `60` minutes for slot and match
  duration. The group count and seed are collected for every format as
  required by the PDF; groups are allocated only for group-to-knockout.
  Collect each participant through
  `collect_participant_record`. Return
  `{"participants": [...], "venue_details": [...], "config": {...}}`.
  Re-prompt malformed values with a clear message.
- `collect_manual_scores(match: dict) -> tuple` — prompt for the two scores of
  one match already confirmed scheduled by `main.py`; return non-negative
  integer `(score_a, score_b)`. Re-prompt invalid scores. Do not decide a
  result or calculate points.
- `collect_manual_knockout_winner(match: dict) -> str` — ask the user to select
  one of the two participant IDs in a tied knockout match; re-prompt until one
  is selected.
- Depends on `participants.py` only for registration validation. `main.py`
  calls these functions. Input failures such as end-of-file raise `EOFError`
  and are reported by `main.py`.

### `participants.py` — participant registration and validation

**Owner:** Member 1.

- `register_participant(participants: list, participant_id: str, name: str) -> list`
  — trim and store the name, then return a new list with the supplied ID and
  name appended. Reject a missing/non-string ID, duplicate ID, empty trimmed
  name, or case-insensitive duplicate name with `ValueError`. IDs are supplied
  by the user, not generated.
- `validate_participants(participants: list) -> None` — verify the participant
  list has non-empty string IDs, trimmed non-empty names, unique IDs, and
  case-insensitively unique names. Do not change the supplied list.
- `ValueError` messages identify the invalid field in plain language. No
  numeric ID pattern is enforced because the PDF does not specify one.
- Depends on no project module. `input_handler.py` uses registration while
  prompting; `main.py` validates the completed list.

### `groups.py` — balanced allocation

**Owner:** Member 2.

- `allocate_groups(participants: list, group_count: int, random_seed: int) -> list`
  — copy and shuffle participant records with a dedicated
  `random.Random(random_seed)`, then distribute them across groups in rotation
  (`G001`, `G002`, and so on). Return group dictionaries with every participant
  ID assigned once and group sizes differing by at most one. Do not mutate the
  input list or consume the score-generation RNG.
- `validate_group_to_knockout(groups: list) -> None` — reject fewer than two
  groups, malformed group records, duplicate/missing participant IDs, or any
  group with fewer than two participants.
- Reject impossible or malformed allocation inputs with `ValueError`.
- Depends only on the participant/group data shapes. `main.py` allocates
  groups only for group-to-knockout; `tournament_formats.py` checks the
  group-to-knockout constraints before generating fixtures.

### `fixtures.py` — round-robin pairings

**Owner:** Member 2.

- `generate_round_robin_fixtures(participant_ids: list, first_match_number: int, group_id=None) -> dict`
  — return `{"matches": [...], "next_match_number": int}`. Generate every
  distinct pairing exactly once, in participant input order. Assign global
  `M` IDs starting at `first_match_number`; set stage to `"league"` without a
  `group_id`, or `"group"` when one is supplied.
- Reject duplicate participant IDs with `ValueError`. Do not assign venues,
  slots, scores, or standings.
- Depends only on the participant, group, and match data shapes.
  `tournament_formats.py` calls it and passes returned matches to
  `scheduling.py`.

### `tournament_formats.py` — format orchestration and configuration

**Owner:** Abraham.

- `validate_tournament_config(config: dict, participants: list, venues: list) -> dict`
  — validate the format, result mode, required input types, and ranges, then
  return a new configuration dictionary with defaults applied. Use
  `random_score_min=0`, `random_score_max=5`, and
  `slot_duration_minutes=match_duration_minutes=60` when these optional
  values are absent. Require
  a positive integer `group_count` for every format because the PDF requires
  collecting it. League and pure knockout require at least two participants.
  Group-to-knockout requires at least two groups and at least twice as many
  participants as groups; after allocation,
  `groups.validate_group_to_knockout` confirms each group has at least two
  participants. Check a positive integer horizon, positive integer durations,
  non-negative integer minimum rest, non-negative integer score bounds with
  minimum no greater than maximum, and venue availability slots that are unique
  integers within the horizon. Require an integer random seed and a result
  mode; manual or random mode must be selected explicitly. Raise
  `ValueError` with a clear message when invalid.
- `build_tournament(participants: list, config: dict, groups=None, first_match_number: int = 1) -> dict`
  — return `{"format": ..., "matches": [...], "bracket": ..., "next_match_number": int}`.
  League: extract participant IDs and pass them to `fixtures.py` directly; do
  not allocate groups. Pure knockout: copy and shuffle participant records
  with a fresh `random.Random(config["random_seed"])`, convert them to
  qualifier records in shuffled order, and pass them to `knockout.py`.
  Group-to-knockout: require balanced groups,
  then generate each group's round-robin fixtures in group order. The match
  counter continues across all groups. For league, `matches` contains all
  fixtures; for pure knockout, it contains only currently ready matches; for
  group-to-knockout, it contains the group stage. `bracket` is `None` for
  league and the initial group stage, and is populated for pure knockout. The
  returned `next_match_number` is passed to later knockout creation.
- `prepare_group_knockout_stage(group_standings: list, completed_group_match_ids: list, first_match_number: int) -> dict`
  — after every group match has a result, select the top two participants per
  group and create the first knockout round. Each item in
  `group_standings` is `{"group_id": ..., "standings": [...]}` in group order.
  Two groups use the lecturer's exact pairing: group 1 winner vs group 2
  runner-up, then group 2 winner vs group 1 runner-up. For three or more
  groups, pair each group's winner with the next group's runner-up, wrapping
  the last group to the first. This makes first-round pairings cross-group.
  Every first-round match lists the completed group-match IDs in `depends_on`.
  Convert qualifiers to the `knockout.py` qualifier records in that exact
  adjacent pairing order. Return
  `{"bracket": ..., "ready_matches": [...], "next_match_number": int}`.
- Invalid configurations, incorrect group sizes, or incomplete group results
  raise `ValueError`. Depends on `groups.py`, `fixtures.py`, `rankings.py`, and
  `knockout.py`.

### `scheduling.py` — time and venue assignment

**Owner:** Abraham.

- `schedule_matches(matches: list, venues: list, config: dict, completed_match_ids: list, existing_schedule: dict) -> dict`
  — process ready candidates in the supplied generated order. For each match,
  test start slots from earliest to latest, and venues in ascending
  `venue_id` order within each slot. Assign the first valid combination.
  Require completed `depends_on` IDs and two resolved participants; defer
  candidates with unresolved participants or prerequisites. Check venue
  availability for the full match duration, venue and participant overlap,
  minimum rest from previous match end to next match start, and the finite
  horizon. Return the accumulated schedule with assignments,
  `unscheduled_match_ids`, and `deferred_match_ids`; if no valid combination
  exists under this order, mark that match unscheduled and continue.
- Call again when knockout results make later matches ready. Pass earlier match
  records, including every match with an existing assignment, together with
  newly ready matches, and pass the existing schedule. Already assigned
  matches are not scheduled again; their records are used to check participant
  conflicts and rest across rounds. Supplied unscheduled or deferred matches
  are reconsidered. Supply all completed match IDs, including prerequisites of
  existing assignments. Reject an existing assignment with unresolved
  participants or incomplete prerequisites with `ValueError`.
- A partial schedule always includes every candidate in either assignments,
  `unscheduled_match_ids`, or `deferred_match_ids`. Reject malformed
  match/venue/configuration data with `ValueError`; never silently drop a
  match.
- First-fit failure only means this deterministic strategy did not place the
  match; it does not prove that no valid schedule exists. Do not report a
  global infeasibility conclusion from a first-fit failure.
- Depends only on the match, venue, schedule, and configuration schemas.
  Called by `main.py` for each available stage.

### `knockout.py` — bracket and winner progression

**Owner:** Abraham.

- `create_bracket(qualifiers: list, format_name: str, first_match_number: int, depends_on: list = None) -> dict`
  — create the bracket and its first ready round. Each qualifier is
  `{"participant_id": str, "group_id": str or None, "group_rank": int or None}`.
  Return `{"bracket": ..., "ready_matches": [...], "next_match_number": int}`.
  `format_name` is `"knockout"` or `"group_to_knockout"`.
  Store that format in the bracket and store each qualifier's group ID in
  `bracket["participant_group_ids"]`.
  For pure knockout, qualifiers arrive in the seed-shuffled order. Let the
  target size be the next power of two at least as large as the entrant count;
  give byes to the first `target size - entrant count` qualifiers, then pair
  the remaining qualifiers in order. Put bye recipients first in the
  advancement order, followed by match winners in pairing order. For
  group-to-knockout,
  `tournament_formats.py` supplies adjacent qualifiers in the agreed
  cross-group pairing order.
  Use the supplied `depends_on` IDs on every first-round match; pure knockout
  starts with an empty list. Reject fewer than two qualifiers, duplicate IDs,
  an unsupported format, or an invalid match number with `ValueError`.
- `resolve_manual_draw(result: dict, winner_id: str) -> dict` — record the
  manually selected winner and set `tie_break_method` to
  `"manual_selection"`. Reject non-draw results or an ID not in the match
  with `ValueError`.
- `resolve_random_draw(result: dict, rng: random.Random) -> dict` — use the
  supplied seeded RNG to select with
  `rng.choice(list(result["scores"].keys()))`, giving each tied participant
  equal probability. Record the winner and set
  `tie_break_method` to `"seeded_random"`. Reject a
  non-draw result with `ValueError`.
- `advance_bracket(bracket: dict, results_by_match: dict, first_match_number: int) -> dict`
  — after every match in the current round has a result, advance winners and
  byes, create the next round, and return the updated bracket,
  `ready_matches`, `champion_id`, and `next_match_number`. Do not advance
  without all results for the current round. Each newly created match lists
  all match IDs from the just-completed round in `depends_on`. Use the stored
  bracket format and participant group map to choose pairings.
- After the pure-knockout opening round, pair entrants in prior-round order.
  In group-to-knockout rounds, scan
  unpaired entrants in order and pair each with the earliest remaining
  entrant from a different group using `participant_group_ids`; if none exists,
  pair with the earliest remaining entrant and flag `same_group_rematch: True`.
  If one entrant remains, advance that entrant by bye. Record bye advances in
  the bracket; they do not get match IDs.
- Reject invalid winners, missing results, or inconsistent brackets with
  `ValueError`. Depends only on the bracket and result data shapes. `main.py`
  supplies result records and the next match number; `tournament_formats.py`
  creates the first round.

### `results.py` — scores and result records

**Owner:** Member 3.

- `create_result(match: dict, score_a: int, score_b: int, result_number: int) -> dict`
  — validate non-negative integer scores and return one result record with ID
  `R` plus the zero-padded `result_number`. `score_a` is for the first match
  participant, `score_b` the second. Set `winner_id` to the winning ID or
  `None` on a draw; initialize `tie_break_method` to `None`.
- `generate_random_results(matches: list, config: dict, rng: random.Random, first_result_number: int) -> dict`
  — return a map keyed by match ID for only the supplied scheduled matches.
  For each score independently, call
  `rng.randint(config["random_score_min"], config["random_score_max"])`;
  bounds are inclusive and default to `0`–`5`. Assign result IDs sequentially
  from `first_result_number`.
- Reject negative/non-integer scores, non-positive/non-integer result numbers,
  invalid score ranges, duplicate match IDs, or malformed/bye
  match records with `ValueError`. The caller maintains the sequential result
  counter, so IDs remain unique across calls.
- `main.py` filters to scheduled matches before calling either function and
  inserts each result by `match_id`. This module never accepts or checks a
  schedule. It depends only on match/result data shapes; `rankings.py` and
  `knockout.py` read its result records.

### `rankings.py` — standings and qualifiers

**Owner:** Member 3.

- `calculate_standings(participant_ids: list, matches: list, results: dict) -> list`
  — calculate played, wins, draws, losses, scores for/against, score
  difference, points, and rank. Use `scores_for - scores_against`. Award
  3/1/0 points for win/draw/loss. Sort points, score difference, and scores
  for descending, then participant ID ascending. `matches` contains completed
  matches only; every supplied match must have a result. Return standings in
  that order, with rank values starting at `1`.
- `select_top_two(standings: list) -> list` — return the first two participant
  IDs for one group's standings; reject fewer than two participants with
  `ValueError`.
- `determine_champion(format_name: str, standings: list, bracket: dict or None, matches: list, results_by_match: dict) -> str or None`
  — for league, return the rank-1 participant ID only when every generated
  league match has a result; otherwise return `None`. For knockout formats,
  return `bracket["champion_id"]` when the final is complete, otherwise
  `None`. Reject malformed data or an unknown format with `ValueError`.
- Reject missing or inconsistent results rather than treating a missing score
  as zero.
- Depends only on the shared result and standing schemas.
  `tournament_formats.py` calls `select_top_two` after all group matches have
  results; `main.py` calls `determine_champion` for final output.

### `display.py` — presentation

**Owner:** Member 4.

- `show_participants(participants: list) -> None` — display participant IDs and
  names.
- `show_groups(groups: list, participants: list) -> None` — display group IDs,
  participant IDs, and names.
- `show_fixtures(matches: list, schedule: dict) -> None` — display match IDs,
  participants, venues, slots, and scheduled, unscheduled, or deferred status
  from supplied data.
- `show_standings(standings: list) -> None` — display supplied standings.
- `show_bracket(bracket: dict) -> None` — display supplied rounds, byes, and
  champion.
- `show_results(matches: list, results_by_match: dict) -> None` — display
  supplied match results and identify matches without results.
- `show_summary(champion_id: str or None, metrics: dict) -> None` — display the
  supplied champion and metrics.
- `show_error(message: str) -> None` — display a clear user-facing message
  supplied by `main.py`.
- Present supplied data only; do not calculate pairings, rankings, schedules,
  or winners. Report absent/unavailable data plainly.
- Depends on no tournament module; called by `main.py`. It performs no
  business calculations.

### `file_handler.py` — input/output files

**Owner:** Member 4.

- `load_tournament_input(path: str) -> dict` — read UTF-8 JSON and return the
  input dictionary with participants, venue details, and configuration.
- `export_match_results(matches: list, results_by_match: dict, output_directory: str = "outputs") -> str`
  — write supplied result records as UTF-8 JSON to
  `match-results.json`. Only scheduled matches receive records from `main.py`.
- `export_standings_csv(standings: list, output_directory: str = "outputs") -> str`
  — write readable standings as UTF-8 CSV to `final-standings.csv`.
- `export_schedule_csv(schedule: dict, matches: list, output_directory: str = "outputs") -> str`
  — write scheduled, unscheduled, and deferred matches as UTF-8 CSV to
  `match-schedule.csv`.
- `export_elimination_stages(bracket: dict, output_directory: str = "outputs") -> str`
  — write the bracket and champion as UTF-8 JSON to `elimination-stages.json`.
- `export_tournament_summary(champion_id: str or None, metrics: dict, output_directory: str = "outputs") -> str`
  — write champion and summary metrics as UTF-8 JSON to
  `tournament-summary.json`. Use JSON `null` for `champion_id` when a partial
  or unfinished run has no champion.
- `export_tournament_outputs(matches, results_by_match, schedule, format_name, standings, bracket, champion_id, metrics, output_directory="outputs") -> None`
  — preflight all applicable destination names, stage the individual exports,
  and publish them without overwriting. If publishing fails, remove files
  created by this batch where possible, checking ownership before removal.
- All writers reject an existing output file with `FileExistsError`; they
  never overwrite silently. The output directory must exist. Report file
  errors and invalid data explicitly. Individual writers return the written
  file path.
  Staged publication uses exclusive destination creation, so files are
  visible while being copied. Abrupt termination or rollback failure can leave
  files behind; ownership checks cannot eliminate concurrent replacement races.
- Invalid JSON raises `json.JSONDecodeError`; file read/write failures raise
  `OSError`. Export functions use the descriptive filenames above in
  `outputs/` by default and allow a custom existing output directory.
- Depends on no tournament module; called by `main.py`. It performs file
  operations only, not tournament calculations.
- Approved export layouts: match results are a JSON object keyed by match ID;
  elimination stages are the bracket object; the summary is a JSON object
  containing `champion_id` and `metrics`. The standings CSV columns are
  `participant_id,played,wins,draws,losses,scores_for,scores_against,score_difference,points,rank`.
  The schedule CSV columns are
  `match_id,participant_a,participant_b,stage,group_id,venue_id,slot,status`.

### `metrics.py` — measurements

**Owner:** Abraham.

- `calculate_metrics(participants: list, matches: list, results: dict, schedule: dict, venues: list, config: dict) -> dict`
  — receive all match records generated so far, not just the current round;
  return:
  `generated_match_count`, `scheduled_match_count`,
  `unscheduled_match_count`, `completed_match_count`,
  `tournament_duration_minutes`, `mean_rest_minutes`,
  `minimum_rest_minutes`, `excluded_participant_ids`,
  `venue_utilization_percent`, and `matches_played_per_participant`.
- Generated count is all playable match records created (byes excluded).
  Scheduled count is unique match IDs in assignments. Unscheduled count is
  generated minus scheduled, including dependency-deferred matches.
  `generated_match_count` covers matches generated by the time metrics are
  calculated; future knockout matches that cannot yet be generated are not
  guessed. Completed count is the number of scheduled matches with result
  records. Reject result records for unknown or unscheduled matches.
- Duration is from the earliest scheduled start to the latest scheduled end;
  start is `slot * slot_duration_minutes`, end is start plus match duration.
  For no assignments, duration is `0`.
- For each participant, consider only scheduled matches with results, order
  them by start time, and calculate each rest interval as next start minus
  previous match end. For participants with at least two completed matches,
  include all their intervals in one aggregate. Return participant IDs with
  fewer than two completed matches in `excluded_participant_ids`, as required
  by the PDF.
  If there are no eligible intervals, return `None` for mean and minimum.
  Mean is the sum of eligible intervals divided by their count; retain full
  numeric precision in metrics and round only when displaying.
- Venue utilisation is scheduled match-duration minutes divided by total
  available venue minutes in the finite horizon, multiplied by 100. Available
  minutes are the sum of each venue's available slots times
  `slot_duration_minutes`. If there are no available minutes, return `None`;
  scheduled assignments with no available minutes are invalid data.
  `matches_played_per_participant` maps each participant ID to the number of
  completed result records involving that participant.
- Reject duplicate assignments, invalid time intervals, or results for
  unknown/unscheduled matches with `ValueError`.
- Depends only on data structures. Called by `experiments.py` and `main.py`;
  `main.py` passes returned metrics to `file_handler.py`.

### `experiments.py` — reproducible comparisons

**Owner:** Abraham.

- `compare_formats(participant_sets: dict, venues: list, base_config: dict) -> list`
  — accept a dictionary mapping participant counts `8`, `16`, and `32` to
  participant-record lists; run league, knockout, and group-to-knockout for
  each set, using `group_count=2` for every run and two balanced groups in the
  last format. Require random result mode. Keep
  the participant records, venue availability, rest interval, and seed
  identical within each participant-count comparison. Use fresh, separate
  seeded RNGs for group allocation and score generation; reinitialize both
  from the same seed for each format. Pure-knockout seeding also starts from
  the configured seed. Return one record per count/format with inputs and
  metrics needed to reproduce it. Each record contains `participant_count`,
  `format`, `participants`, `venues`, `config`, `schedule`, `metrics`, and
  `status` (`"complete"` or `"partial"`). A partial record reports the
  accumulated schedule and metrics for matches generated so far when first-fit
  scheduling leaves a match unplaced; it does not claim global infeasibility.
- Reject missing required participant counts or invalid shared inputs with
  `ValueError`; do not compare mismatched conditions. Do not define a runtime
  pass/fail threshold. A seeded generator is supplied to `results.py`; group
  allocation uses its own `random.Random(seed)` so allocation does not shift
  the score sequence.
- Depends on `participants.py`, `groups.py`, `tournament_formats.py`,
  `scheduling.py`, `results.py`, `rankings.py`, `knockout.py`, and `metrics.py`.

## 4. Validation and error conventions

These are proposed conventions for approval:

- Core functions accept the documented dictionaries/lists, validate their
  inputs, and raise the built-in `ValueError` for invalid data. They do not
  print prompts or catch errors from unrelated modules.
- File functions let `OSError` (and clear parsing errors) reach the caller;
  they do not silently ignore failed reads or writes.
- `input_handler.py` and `display.py` are the only modules responsible for
  terminal interaction. `main.py` may catch expected errors and pass a concise
  explanation to `display.show_error` before stopping the run; it must not
  conceal the cause.
- Input collection retries invalid user values; end-of-file raises
  `EOFError`. Display functions return `None` and do not calculate business
  values.
- Do not use `assert` as user-input validation. Do not invent fallback scores,
  rankings, schedules, winners, or empty success results.
- Validate a stage before passing it to the next module. Functions should not
  mutate caller-owned inputs unless the final approved contract explicitly
  says otherwise.

## 5. Module dependency flow

```text
input_handler -> participants
main -> input_handler, participants, groups (group-to-knockout only),
       tournament_formats, scheduling, results, rankings, knockout, display,
       file_handler, metrics, experiments
tournament_formats -> groups, fixtures, rankings, knockout
experiments -> participants, groups, tournament_formats, scheduling, results,
               rankings, knockout, metrics
```

Other core modules use the shared data structures without importing interface
modules. In particular, `results.py` has no scheduling dependency; `main.py`
performs the scheduled-match check before calling it. `display.py` and
`file_handler.py` do not calculate tournament data. No core module calls
`main.py`.

## 6. Integration workflow

1. `input_handler.collect_tournament_input` reads participant IDs/names,
   format, group count, seed, venue details, result mode, and scheduling
   values. It calls `participants.register_participant` as each participant
   is entered. `main.py` validates the completed list, assigns venue IDs, and
   validates the configuration.
2. Only for group-to-knockout, `main.py` calls `groups.allocate_groups` with
   the participant records, group count, and seed, then validates the groups.
   League and pure knockout do not allocate groups.
3. `tournament_formats.py` asks `fixtures.py` for league or group pairings, or
   `knockout.py` for a knockout bracket. League fixtures are generated directly
   from participant IDs. The format coordinator returns the initial playable
   matches and any bracket state.
4. `scheduling.py` assigns candidate matches, returning an accumulated
   schedule plus unscheduled and dependency-deferred IDs. On later knockout
   rounds, `main.py` passes earlier match records alongside newly ready matches,
   all completed match IDs, and the accumulated schedule. Earlier assignments
   are retained without scheduling them again. It displays and exports a
   partial schedule when matches cannot be placed.
5. Before requesting scores, `main.py` filters current-stage matches to IDs
   in schedule assignments that do not already have results. Manual scores
   come from `input_handler.py` and are validated
   by `results.py`; random scores use a separate
   `random.Random(config["random_seed"])` generator and independent inclusive
   `randint` calls for each participant score. Group allocation uses its own
   seeded RNG. The result counter advances only after successful result
   creation. Unscheduled and deferred matches never receive results.
6. `main.py` stores each result by its `match_id`. `rankings.py` calculates
   standings from completed matches. For group-to-knockout, all group matches
   must be completed before `tournament_formats.py` selects two qualifiers
   from each group and prepares the knockout bracket.
7. For a tied knockout score, manual mode asks `input_handler.py` for the
   winner and calls `knockout.resolve_manual_draw`; random mode calls
   `knockout.resolve_random_draw` with the seeded generator. `main.py` stores
   the updated result, then asks `knockout.py` to advance. Repeat scheduling
   and result entry until there is a champion or the finite horizon leaves
   matches unscheduled.
8. `display.py` presents supplied data; `metrics.py` calculates the documented
   measures; `file_handler.py` writes the requested files. `experiments.py`
   repeats the process with controlled inputs.

Format-specific paths:

- **League:** participant IDs → round-robin fixtures → schedule → results →
  standings and champion. No groups are allocated.
- **Pure knockout:** participant records → dedicated seeded shuffle → byes for
  the first shuffled entrants, then pairs
  from the remaining order → schedule ready matches → results and draw
  resolution → advance the bracket until a champion is known.
- **Group-to-knockout:** balanced random groups → round-robin fixtures per
  group → schedule and results → group standings and top-two qualifiers →
  cross-group knockout bracket → schedule, results, and progression.

Members should implement against these schemas and signatures only after
approval. If an implementation needs a cross-module contract change, propose
it to Abraham before changing callers or merging.

## 7. End-to-end data-flow example

For a league, terminal input returns registered participant records, raw venue
details, and configuration. It includes a group count and seed because the PDF
requires collecting them, but the league path does not allocate groups:

```text
tournament_input = input_handler.collect_tournament_input()
participant_records = tournament_input["participants"]
participants.validate_participants(participant_records)
venues = main.assign_venue_ids(tournament_input["venue_details"])
config = tournament_formats.validate_tournament_config(
    tournament_input["config"], participant_records, venues)
tournament = tournament_formats.build_tournament(
    participant_records, config)
schedule = scheduling.schedule_matches(
    tournament["matches"], venues, config, [],
    {"assignments": [], "unscheduled_match_ids": [], "deferred_match_ids": []})
scheduled_match_ids = []
for assignment in schedule["assignments"]:
    scheduled_match_ids.append(assignment["match_id"])
scheduled_matches = []
for match in tournament["matches"]:
    if match["match_id"] in scheduled_match_ids:
        scheduled_matches.append(match)
results_by_match = {}
next_result_number = 1
for match in scheduled_matches:
    score_a, score_b = input_handler.collect_manual_scores(match)
    result = results.create_result(
        match, score_a, score_b, next_result_number)
    results_by_match[result["match_id"]] = result
    next_result_number = next_result_number + 1
participant_ids = []
for participant in participant_records:
    participant_ids.append(participant["participant_id"])
standings = rankings.calculate_standings(
    participant_ids, scheduled_matches, results_by_match)
champion_id = rankings.determine_champion(
    "league", standings, None, tournament["matches"], results_by_match)
metric_values = metrics.calculate_metrics(
    participant_records, tournament["matches"], results_by_match,
    schedule, venues, config)
display.show_standings(standings)
output_directory = "outputs"
file_handler.export_standings_csv(standings, output_directory)
file_handler.export_match_results(
    tournament["matches"], results_by_match, output_directory)
file_handler.export_tournament_summary(
    champion_id, metric_values, output_directory)
```

The example's result ID counter advances only after a valid result is created.
The exports use descriptive filenames in `outputs/` unless `main.py` is given
a different existing output directory. If a target filename already exists,
the writer raises `FileExistsError` instead of overwriting it.
In random mode, `main.py` imports `random`, creates one
`rng = random.Random(config["random_seed"])` per tournament run, and reuses it
for score generation and random knockout draws. It passes the current
`next_result_number` to
`results.generate_random_results(scheduled_matches, config, rng, next_result_number)`.
Each participant score is generated independently with `rng.randint` and the
configured inclusive bounds. It still filters by schedule first, then advances
the counter by the number of returned results. This score generator is
separate from the generator used by group allocation, so grouping does not
change the score sequence. Random knockout draws use the seeded RNG and choose
each tied participant with equal probability.

For group-to-knockout, `main.py` first allocates and validates groups, then
`tournament_formats.build_tournament` creates group fixtures. After all group
matches are scheduled and have results, `rankings.py` calculates standings
per group. `tournament_formats.prepare_group_knockout_stage` selects and orders
the qualifiers and receives the completed group-match IDs; `knockout.py`
creates the first round with those prerequisites. `main.py` repeats
scheduling and result entry for ready rounds; it applies the configured draw
resolution and advances the bracket until there is a champion or unscheduled
matches remain.

For pure knockout, `tournament_formats.build_tournament` shuffles a copy of the
participant records with a fresh RNG seeded from the configuration. The
bracket gives the required number of byes to the first participants in that
shuffled order, then pairs the remaining participants in order.

## 8. Approval status

The automatic participant-ID recommendation is not applied because the PDF
requires reading unique participant IDs. Participants continue to enter their
own IDs. All six final corrections are reflected in the contracts and examples.
No blocking requirement conflict remains.

Phase 1 is ready for Abraham's approval. Implementation remains gated on that
approval.

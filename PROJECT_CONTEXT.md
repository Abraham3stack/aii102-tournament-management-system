# Project Context

## Verified assignment

- **Project:** Project 03 – Automated Tournament Management System
- **Course:** AII102 – Programming and Problem Solving
- **Institution:** Near East University, Faculty of AI & Informatics
- **Term:** 2026–27 Fall Semester
- **Language:** Python 3
- **Team:** Five students
- **Assignment source:** `docs/Project3_Automated_Tournament_Management_System.pdf`
- **Registration rules source:** `docs/project-rules.png`

The assignment PDF is three pages and its text is extractable. The supplied
registration-rules image is legible. These lecturer-provided documents are the
source of truth where requirements differ from summaries or assumptions.

## Verified functional scope

1. **Participants and groups:** Read unique participant IDs, names, group count,
   and a random seed; reject invalid inputs. Randomly allocate participants to
   balanced groups whose sizes differ by at most one.
2. **Formats:** Support single round-robin league, single-elimination knockout,
   and group-to-knockout. Generate each league pairing exactly once, advance
   winners, and handle non-power-of-two knockout brackets with byes.
3. **Scheduling:** Assign matches to time slots and venues; respect venue
   availability; prevent participant and venue clashes; enforce a configurable
   minimum rest interval; schedule knockout rounds only after prerequisite
   results exist; use a finite horizon and report infeasible/unscheduled
   matches.
4. **Results and ranking:** Accept manual scores or generate seeded random
   scores. Award 3 points for a win, 1 for a draw, and 0 for a loss. Rank by
   points, score difference, scores for, then participant ID. Resolve knockout
   draws through a documented tie-break procedure. Advance the top two from
   each group.
5. **Displays, exports, and metrics:** Display groups, fixtures, standings, and
   knockout brackets. Export match results, final rankings or elimination
   stages, and champion. Report match count, total duration, and participant
   rest statistics.
6. **Experiments:** Compare all three formats using identical participant
   lists, venue availability, rest requirements, and random seeds. Use at least
   8, 16, and 32 participants; use two balanced groups for group-to-knockout.
   Report match count, tournament duration, mean and minimum rest intervals,
   venue utilization, and matches played per participant. Explain trade-offs
   between fairness, duration, and resource use.
7. **Tests:** Document at least six tests covering normal, boundary, and invalid
   inputs. Required scenarios include uneven groups, a knockout bracket needing
   byes, tied league standings, tied knockout scores, limited venue
   availability, and duplicate participant IDs. Each test records input,
   expected result, actual result, and pass/fail; use reproducible inputs or
   fixed seeds.

The assignment requires the scheduling horizon, slot duration, rest interval,
and venue availability to be defined in the input. For rest statistics,
exclude participants who play fewer than two matches and report that
exclusion.

### Worked scenario from the assignment

Eight teams (A–H), two groups of four, two venues, one-hour slots, and at least
one empty slot between matches for each team. The top two teams in each group
advance. Each group winner meets the other group's runner-up in the semifinals.
Expected: 12 group matches, two semifinals, and one final (15 total); no
participant or venue clashes; all rest constraints satisfied; exactly one
champion. The assignment also gives 28 matches for a pure league and 7 for a
pure knockout with these eight teams.

## Technical and submission constraints

- Use Python 3, functions, loops, conditionals, and fundamental data structures.
- Standard-library file I/O, timing, and random generation are allowed.
- OOP is prohibited. Do not use external tournament scheduling, bracket
  generation, or optimization libraries.
- GUI is optional, not part of this initial foundation.
- The final submission is a ZIP with Python sources, sample inputs, generated
  outputs, a README with exact execution instructions, and a PDF report,
  submitted via DEBIM.
- The report must use the separate MS Word template supplied on DEBIM.
  Required report sections: problem definition; assumptions and constraints;
  algorithm design (pseudocode or flowchart); implementation and data
  structures; test cases; experimental results and comparison; limitations and
  conclusion; references and disclosure of external assistance.
- Students must understand, explain, and demonstrate their implementation.
  Cite external sources and disclose AI assistance. Failure to use the supplied
  report template (apart from minor formatting errors) means the project will
  not be considered for evaluation.
- Assignment deadline: 08 January 2027, 17:00.
- The project-rules image separately states that teams may have at most five
  students, project/team registration is due 15 December 2026 at 17:00, and
  changes to submitted membership or project selection are prohibited. The
  image's date is retained as written; confirm any discrepancy with the
  lecturer rather than altering it.

## Initial architecture and module boundaries

The project is intentionally interface-independent. `main.py` will coordinate
the application; input/output interaction belongs in `input_handler.py` and
`display.py`. Tournament rules and data transformations belong in the focused
core modules, not in the interface layer. `file_handler.py` owns file
serialization and export; it does not calculate tournament results.

| File | Intended responsibility |
| --- | --- |
| `main.py` | Application entry point and high-level coordination; no tournament rules. |
| `input_handler.py` | Collect and validate user-provided values; terminal interaction can later be replaced without rewriting core logic. |
| `participants.py` | Participant records represented with permitted fundamental data structures; registration and unique-ID validation. |
| `groups.py` | Balanced random group allocation and group-related validation. |
| `fixtures.py` | League pairing generation, separate from assigning dates/venues. |
| `tournament_formats.py` | Format-level orchestration/configuration across league, knockout, and group-to-knockout modules. |
| `scheduling.py` | Venue/time-slot assignment, availability, conflicts, rest constraints, horizon, and unscheduled matches. |
| `knockout.py` | Bracket progression, prerequisites, byes, and coordination of the approved draw tie-break. |
| `results.py` | Manual and seeded-random match score entry/generation. |
| `rankings.py` | Standings, points, and the specified ranking order. |
| `display.py` | Presentation of groups, fixtures, standings, and brackets; no business logic. |
| `file_handler.py` | Reading/writing inputs and required exports; no tournament calculations. |
| `metrics.py` | Match, duration, rest, venue-utilization, and per-participant measurements. |
| `experiments.py` | Reproducible format comparisons and experiment reporting. |
| `tests/` | Documented tests and, when implementation begins, automated tests. |
| `data/` | Sample/input data. |
| `outputs/` | Generated results and reports. |
| `docs/` | Lecturer documents and project documentation. |

These are intended boundaries, not implementations. In particular,
`tournament_formats.py` coordinates the formats; pairing generation stays in
`fixtures.py`, group allocation in `groups.py`, and bracket progression in
`knockout.py`.

## Team responsibilities

- **Abraham (Technical Lead):** scheduling, knockout progression, architecture
  coordination, code review, and integration.
- **Member 1:** participant registration, validation, and input handling.
- **Member 2:** balanced group allocation and round-robin fixture generation.
- **Member 3:** manual/random results and standings.
- **Member 4:** display, file exports, and testing support.

These are initial ownership boundaries. Agree and preserve shared function
interfaces before integrating dependent modules.

## Git workflow

- `main`: stable, approved versions.
- `develop`: shared integration branch.
- Each member works on an individual feature branch.
- Pull requests target `develop`; Abraham reviews and approves integration.
- Never merge `develop` into `main` without Abraham's explicit approval.

## Experiment integration decisions

- Each comparison record contains `participant_count`, `format`, `participants`,
  `venues`, `config`, `schedule`, `metrics`, and `status` (`complete` or
  `partial`).
- If first-fit scheduling leaves matches unplaced, return a partial record with
  the scheduling outcomes and metrics for matches generated so far.

## Open decisions (not specified precisely by the documents)

Confirm these with Abraham/lecturer before implementing affected behavior:

- Participant ID format and any constraints on names.
- Input file/interaction schema and exact invalid-input policy.
- Random-score generation range/distribution.
- The exact procedure for resolving tied knockout scores.
- Slot indexing and how the configurable rest interval maps to the example's
  “one empty slot” rule.
- The exact definitions/formulas for total tournament duration, rest interval,
  and venue utilization, including any rounding convention.
- Whether a group-to-knockout tournament may use more than two groups: the PDF
  requires at least two groups and at least two participants per group, says
  support two or more groups and byes, but only defines the experiment with two
  balanced groups.
- The PDF requires performance metrics and format comparisons but does not
  specify a runtime benchmark or performance threshold.
- The project-rules image gives a project registration deadline of 15 December
  2026, 17:00; confirm with the lecturer if its date/time conflicts with other
  current course information.

## Current status

The application coordinator, participant registration, terminal input, group
allocation, fixture generation, scheduling, knockout progression, tournament
formats, metrics, and experiment comparison workflow are implemented with
focused tests. Results, rankings, display, and file operations are still
placeholders. The coordinator and experiments therefore cannot run end to end;
their tests mock those unfinished dependencies. No GUI is implemented.

The approved display interface does not yet support individual match-score
display. Adding that capability requires team review and approval.

# AII102 Tournament Management System

Python 3 foundation for the AII102 Project 3 team project at Near East
University. The approved contracts and assignment context are documented in
`docs/` and `PROJECT_CONTEXT.md`.

## Setup and run

Install Python 3; no third-party packages are required. From the repository
root, run:

```text
python3 main.py
```

The application coordinator, participant registration, terminal input, group
allocation, fixture generation, scheduling, knockout progression, tournament
formats, results, rankings, metrics, and experiment comparisons are implemented.
Display and file operations are still placeholders, so a complete interactive
tournament cannot yet run.
Terminal setup prompts for participant records, configuration, and venues.
Enter venue availability as comma-separated zero-based slots, or leave it
blank when a venue has no available slots.

The approved display interface does not provide a way to show individual
match scores. The coordinator passes results to the match-results exporter,
but actual export depends on the unfinished file handler. A score-display
interface needs team review and approval before it can be added.

## Project structure

The root Python modules separate input, participant and group handling,
fixtures, tournament formats, scheduling, knockout progression, results,
rankings, display, file operations, metrics, and experiments. `data/`,
`outputs/`, and `tests/` are reserved for project data, generated files, and
tests.

## Constraints

- Use beginner-friendly Python functions and built-in data structures.
- Use the Python standard library only; do not use classes or tournament
  libraries.
- Keep presentation, file handling, and tournament responsibilities separate.
- Review `AGENTS.md`, `PROJECT_CONTEXT.md`, and
  `docs/MODULE_CONTRACTS.md` before contributing.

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
Terminal display and file exports are implemented.
Terminal setup prompts for participant records, configuration, and venues.
Enter venue availability as comma-separated zero-based slots, or leave it
blank when a venue has no available slots.

Outputs are written to the existing `outputs/` directory. Existing output files
are never overwritten; all destinations are checked before staging the batch.
Move or rename old output files before another run. A custom existing output
directory can be passed to `main.run_application`. Abrupt termination or
rollback failure can leave files behind. Files are visible while being copied;
rollback checks ownership but cannot eliminate concurrent replacement races.

Run the complete test suite from the repository root with:

```text
python3 -m unittest discover -v
```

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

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

The entry point prints a setup-status message. Tournament behavior is not
implemented yet; module functions are placeholders and raise
`NotImplementedError`.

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

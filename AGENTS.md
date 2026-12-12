# Project Instructions

## Authority and scope

- Treat `docs/Project3_Automated_Tournament_Management_System.pdf` as the
  authoritative source for assignment requirements. Treat
  `docs/project-rules.png` as the authoritative source for project registration
  rules.
- Do not infer unspecified requirements. Record open decisions in
  `PROJECT_CONTEXT.md` and obtain Abraham's approval before settling them.
- This repository is currently a scaffold. Do not implement tournament
  algorithms, scheduling, result calculations, or a GUI until Abraham has
  reviewed and approved this foundation.

## Permanent technical constraints

- Use Python 3 and the standard library only unless a requirement is reviewed
  and approved.
- Do not use classes, custom objects, or object-oriented architecture. Use
  functions and fundamental data structures such as lists and dictionaries.
- Do not use external tournament, scheduling, bracket-generation, or
  optimisation libraries. Implement required core algorithms yourselves.
- Keep core logic independent of the interface. Terminal or future GUI code
  must not contain tournament business logic.
- Keep modules focused on their responsibilities in `PROJECT_CONTEXT.md`.
  Coordinate shared interfaces before changing cross-module contracts.
- Do not add frameworks, dependencies, algorithms, or features outside the
  approved scope.
- Make changes understandable and explainable by all five team members. Add
  focused tests and update documentation when implementing approved behavior.
- Disclose AI assistance in the final academic report and cite external sources.

## Collaboration and Git workflow

- `main` is reserved for stable, approved versions; `develop` is the integration
  branch.
- Work on individual feature branches and submit pull requests targeting
  `develop`.
- Abraham reviews and approves integration. Never merge `develop` into `main`
  without Abraham's explicit approval.
- Do not commit credentials or other secrets.

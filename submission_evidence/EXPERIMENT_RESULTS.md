# Tournament format experiments

## Reproduction

Run from the repository root with Python 3.14.6:

```text
python3 -B submission_evidence/generate.py submission_evidence/reproduced
diff -r submission_evidence/generated submission_evidence/reproduced
```

The output directory must not already exist. The generator creates the three
input datasets, runs `experiments.compare_formats`, and runs the actual terminal
application for the three eight-participant examples. It checks that those
application metrics agree with the corresponding experiment records.

The inputs are in [generated/inputs/](generated/inputs/). They use the
application's input dictionary structure; `format` is initially `league` and is
changed for each comparison. The terminal application prompts for input rather
than loading these files directly.

All runs use seed **13**, two groups, seeded random scores from 0 to 5
inclusive, and two venues available for every slot from 0 through 599. The
finite horizon is 600 slots; slot and match duration are 60 minutes and minimum
rest is 60 minutes. Participant lists and these conditions are identical
between formats at each size. Group allocation, knockout seeding, and result
generation use separate seeded random streams as documented in the contracts.

## Results

All nine runs completed. Times are minutes; percentages are rounded to two
decimal places. The last column is the observed range of matches played per
participant.

| Participants | Format | Completed matches | Duration | Mean rest | Minimum rest | Venue use | Matches per participant |
|---:|---|---:|---:|---:|---:|---:|---:|
| 8 | League | 28 | 1,080 | 87.50 | 60 | 2.33% | 7 |
| 8 | Group-to-knockout | 15 | 600 | 65.45 | 60 | 1.25% | 3–5 |
| 8 | Knockout | 7 | 360 | 70.00 | 60 | 0.58% | 1–3 |
| 16 | League | 120 | 3,900 | 116.79 | 60 | 10.00% | 15 |
| 16 | Group-to-knockout | 59 | 2,220 | 120.59 | 60 | 4.92% | 7–9 |
| 16 | Knockout | 15 | 600 | 98.57 | 60 | 1.25% | 1–4 |
| 32 | League | 496 | 15,240 | 256.56 | 60 | 41.33% | 31 |
| 32 | Group-to-knockout | 243 | 7,800 | 140.35 | 60 | 20.25% | 15–17 |
| 32 | Knockout | 31 | 1,080 | 206.00 | 60 | 2.58% | 1–5 |

The unrounded metrics and complete schedules are in
[comparison.json](generated/comparison.json); a compact table is in
[comparison.csv](generated/comparison.csv). Every individual participant's
match count is in [matches-per-participant.csv](generated/matches-per-participant.csv).
The JSON metrics identify participants excluded from rest calculations because
they played fewer than two matches: 4, 8, and 16 participants in the 8-, 16-,
and 32-participant knockout runs respectively; none in the other runs.

## Comparison and limitations

- League gives every participant the same number of matches, but has the most
  matches, longest duration and highest venue use in these runs.
- Knockout uses the fewest matches and shortest duration, but half of entrants
  play only once. Group-to-knockout gives every entrant a group stage and falls
  between the other formats in match count and duration.
- Venue use divides scheduled match minutes by all available minutes in the
  600-slot horizon, not by tournament duration. The long horizon therefore
  contributes to the low percentages.
- Mean rest includes intervals only for participants who played at least two
  matches. First-fit scheduling and one seed are used; these observations do
  not establish optimal schedules or results for other seeds.

The retained application exports are in
[8-league/](generated/8-league/),
[8-group_to_knockout/](generated/8-group_to_knockout/), and
[8-knockout/](generated/8-knockout/). This evidence is not a substitute for the
required final report using the lecturer's template.

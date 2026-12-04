# Undervisited Radar — rank the next Roblox breakout

A make.fun entry for "Undervisited Radar: Rank the Next Roblox Breakout".

The program (`main.py`, Python 3.13, stdlib only) reads one JSON snapshot of
Roblox game records and writes a ranked shortlist of at most 10 game ids: the
games under 25,000 total visits it expects to pass 100,000 visits within the
30 days after the snapshot, likeliest first.

## Method (in brief)

- **Week-kind detection from platform drift**: the ratio of mean daily visits
  over the last 7 days to the prior 7 days, taken over established games
  (>= 25k visits), tells whether the whole platform is drifting up (viral
  week), flat (normal), down (quiet) or down harder (a week where nothing
  broke out — answered with an empty list, as any pick scores 0 there).
- **Per-game growth model**: each eligible game's daily visits are extrapolated
  over the next 30 days with a damped-trend extrapolation that discounts
  one-day spikes, then compared against the 100k breakout line.
- **Confidence-ordered shortlist**: games are ranked by estimated breakout
  probability; a game joins the list only while its probability beats the
  marginal score it would add, so extra picks are not wasted.

## Input / output contract

For each test case the program is run with only that case's input mounted: it
reads every `<id>.in` under `/input` and writes `/output/<id>.out` with
`{"ranked": [...]}`.

## Build / run

No build step; Python 3.13, standard library only.

```
python3 main.py                 # reads /input/*.in, writes /output/*.out
```

Local grading with the kit:

```
node cli/makefun.mjs grade-local --kit . --bot <repository> --driver docker
```

## Licence

Licence: MIT — see LICENSE.

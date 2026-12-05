#!/usr/bin/env python3
"""
Undervisited Radar checker (Python): python3 checker.py <input> <expected> <output>
Exit 0 accepts, 1 rejects, 2 is checker's own fault.
"""

import sys
import json
import math


def main():
    if len(sys.argv) != 4:
        print("Usage: checker.py <input> <expected> <output>")
        sys.exit(2)

    in_path, exp_path, out_path = sys.argv[1:4]

    try:
        with open(in_path, 'r') as f:
            snapshot = json.load(f)
        with open(exp_path, 'r') as f:
            expected = json.load(f)
    except Exception as e:
        print(f"checker fault: cannot read the input or the reference ({e})")
        sys.exit(2)

    if not snapshot or not isinstance(snapshot.get('games'), list):
        print("checker fault: the input has no games list")
        sys.exit(2)

    visits = {str(g['id']): g['visits'] for g in snapshot['games']}

    truth = expected.get('breakouts') or expected.get('ranked')
    if truth is None:
        print("checker fault: the reference has no breakouts")
        sys.exit(2)

    bar = expected.get('pass_at', 1)

    try:
        with open(out_path, 'r') as f:
            text = f.read()
    except Exception:
        print("rejected: the answer is missing or not valid UTF-8")
        sys.exit(1)

    if text.startswith('﻿'):
        text = text[1:]

    try:
        answer = json.loads(text)
    except Exception:
        print("rejected: the answer is not JSON")
        sys.exit(1)

    picks = answer if isinstance(answer, list) else (answer.get('ranked') if isinstance(answer, dict) else None)
    if picks is None:
        print("rejected: the answer is neither {'ranked': [...]} nor a JSON array")
        sys.exit(1)

    if len(picks) > 10:
        print(f"rejected: {len(picks)} picks, at most 10")
        sys.exit(1)

    seen = set()
    for i, id in enumerate(picks):
        if not isinstance(id, str):
            print(f"rejected: pick {i + 1} is not a string")
            sys.exit(1)
        if id in seen:
            print(f"rejected: pick {i + 1} repeats an earlier pick")
            sys.exit(1)
        seen.add(id)
        if id not in visits:
            print(f"rejected: pick {i + 1} is no game id of this snapshot")
            sys.exit(1)
        if not (visits[id] < 25000):
            print(f"rejected: pick {i + 1} has 25,000 visits or more")
            sys.exit(1)

    T = set(truth)
    if len(picks) == 0:
        score = 1.0 if len(T) == 0 else 0.0
    else:
        gain = 0.0
        for i, id in enumerate(picks):
            if id in T:
                gain += 1.0 / math.log2(i + 2)
        n = max(len(picks), min(len(T), 10))
        ideal = sum(1.0 / math.log2(i + 2) for i in range(n))
        score = gain / ideal

    pass_result = score >= bar - 1e-9
    print(f"score {score:.4f}, bar {bar}: {'pass' if pass_result else 'fail'}")
    sys.exit(0 if pass_result else 1)


if __name__ == "__main__":
    main()
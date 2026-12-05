#!/usr/bin/env python3
"""Debug script to analyze failing snapshots."""

import sys
import json
import math
from typing import List, Dict, Any

# Import our scoring functions
sys.path.insert(0, '.')
from main import compute_features, detect_week_type, score_game


def analyze_snapshot(input_path: str, ref_path: str):
    with open(input_path, 'r') as f:
        snapshot = json.load(f)
    with open(ref_path, 'r') as f:
        expected = json.load(f)

    week_type = detect_week_type(snapshot['games'])
    print(f"\n=== {input_path} ===")
    print(f"Week type: {week_type}")
    print(f"Total games: {len(snapshot['games'])}")

    eligible = [g for g in snapshot['games'] if g['visits'] < 25000]
    print(f"Eligible games: {len(eligible)}")

    truth = expected.get('breakouts') or expected.get('ranked')
    print(f"Actual breakouts ({len(truth)}): {truth}")

    scored = []
    for game in eligible:
        s = score_game(game, week_type)
        f = compute_features(game)
        scored.append({
            'id': game['id'],
            'score': s,
            'recent3': f['recent3'],
            'recent7': f['recent7'],
            'cv': f['cv3'] if f['is_new'] else f['cv7'],
            'velocity_trend': f['velocity_trend'],
            'engagement_score': f['engagement_score'],
            'days': f['days'],
            'visits': f['visits'],
            'is_new': f['is_new'],
            'accel3': f['accel3'],
            'growth_slope': f['growth_slope'],
            'growth_consistency': f.get('growth_consistency', 0),
            'spike_ratio': f['spike_ratio'],
        })

    scored.sort(key=lambda x: x['score'], reverse=True)

    # Determine threshold
    if week_type == "nothing":
        threshold = float("inf")
        max_picks = 0
    elif week_type == "quiet":
        threshold = 250
        max_picks = 4
    elif week_type == "normal":
        threshold = 220
        max_picks = 8
    elif week_type == "viral":
        threshold = 120
        max_picks = 10
    else:
        threshold = 150
        max_picks = 10

    print(f"\nThreshold: {threshold}, Max picks: {max_picks}")
    print("\nTop 20 scored games:")
    for i, s in enumerate(scored[:20]):
        is_breakout = "🎯" if s['id'] in truth else "  "
        picked = "✓" if s['score'] >= threshold else " "
        print(f"  {i+1:2d}. {is_breakout} {picked} {s['id']:>8s} score={s['score']:.1f} recent3={s['recent3']:.0f} vt={s['velocity_trend']:.2f} cv={s['cv']:.2f} eng={s['engagement_score']:.2f} days={s['days']} visits={s['visits']} new={s['is_new']} accel={s['accel3']:.0f} gs={s['growth_slope']:.1f} gc={s['growth_consistency']:.2f} spike={s['spike_ratio']:.1f}")

    filtered = [s for s in scored if s['score'] >= threshold]
    picks = [s['id'] for s in filtered[:max_picks]]
    print(f"\nPicks ({len(picks)}): {picks}")

    # Score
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
    print(f"Score: {score:.4f}, bar: {expected.get('pass_at', 1)}")


if __name__ == "__main__":
    base = "../u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4-kit/examples"
    for i in ["01", "02", "04", "06", "09"]:
        analyze_snapshot(f"{base}/input/p{i}.in", f"{base}/reference/p{i}.out")
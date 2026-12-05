#!/usr/bin/env python3
"""Debug p04 specific breakouts."""

import sys
import json
import math
sys.path.insert(0, '.')
from main import compute_features, detect_week_type, score_game

with open("../u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4-kit/examples/input/p04.in", 'r') as f:
    snapshot = json.load(f)

week_type = detect_week_type(snapshot['games'])
print(f"Week type: {week_type}")

breakouts = ['g22937', 'g11256', 'g63740', 'g18291', 'g93851']

for bid in breakouts:
    game = next(g for g in snapshot['games'] if g['id'] == bid)
    f = compute_features(game)
    s = score_game(game, week_type)
    print(f"\n{bid}: score={s:.1f}")
    print(f"  visits={game['visits']}, days={game['days_since_release']}, recent3={f['recent3']:.0f}, recent7={f['recent7']:.0f}")
    print(f"  vt={f['velocity_trend']:.2f}, cv={f['cv3'] if f['is_new'] else f['cv7']:.2f}, eng={f['engagement_score']:.2f}")
    print(f"  is_new={f['is_new']}, launch={f.get('is_launch_phase')}, accel3={f['accel3']:.0f}")
    print(f"  growth_slope={f['growth_slope']:.1f}, gc={f['growth_consistency']:.2f}, spike={f['spike_ratio']:.1f}, spike_pen={f['spike_penalty']:.1f}")

# Also check top non-breakouts
print("\n\nTop non-breakouts:")
eligible = [g for g in snapshot['games'] if g['visits'] < 25000]
scored = []
for game in eligible:
    s = score_game(game, week_type)
    f = compute_features(game)
    scored.append({
        'id': game['id'],
        'score': s,
        'recent3': f['recent3'],
        'vt': f['velocity_trend'],
        'eng': f['engagement_score'],
        'is_new': f['is_new'],
        'days': f['days'],
        'is_breakout': game['id'] in breakouts
    })

scored.sort(key=lambda x: x['score'], reverse=True)
for i, s in enumerate(scored[:20]):
    if not s['is_breakout']:
        print(f"  {i+1:2d}. {s['id']} score={s['score']:.1f} r3={s['recent3']:.0f} vt={s['vt']:.2f} eng={s['eng']:.2f} new={s['is_new']} days={s['days']}")
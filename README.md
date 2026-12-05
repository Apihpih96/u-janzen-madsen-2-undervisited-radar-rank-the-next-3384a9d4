# Undervisited Radar: Rank the Next Roblox Breakout

Forecasting program for the make.fun competition "Undervisited Radar: Rank the Next Roblox Breakout".

## Overview

This program reads Roblox game snapshots and ranks up to 10 eligible games (< 25k visits) most likely to break out (reach 100k visits within 30 days).

## Approach (v14)

The scoring model combines multiple signals with week-type adaptive thresholds:

### Key Features
1. **Engagement**: Favorite rate (favorites/visits) and average session time
2. **Growth Velocity**: Recent vs early daily visits trend (velocity_trend)
3. **Recent Velocity**: 3-day average daily visits (recent3)
4. **Consistency**: Coefficient of variation (CV) on post-release days
5. **Growth Slope**: Linear regression slope on post-release days with R² consistency
6. **Acceleration**: Recent3 vs previous 3 days
7. **Launch Phase Detection**: First 7 post-release days get no spike penalty
8. **Recency**: Newer games get small boost

### Week-Type Adaptive Strategy
- **Nothing week** (platform declining, trend < 0.92): 0 picks, threshold = ∞
- **Quiet week** (flat platform, trend < 1.02): 4 picks, threshold = 250, heavy penalty for low velocity
- **Normal week** (moderate growth, trend < 1.20): 8 picks, threshold = 220, boost high velocity_trend established games
- **Viral week** (high growth, trend ≥ 1.20): 10 picks, threshold = 100, aggressive boost for high velocity_trend

### Key Innovations
- **Launch phase protection**: Games in first 7 post-release days don't get spike penalties (launch growth ≠ anomaly)
- **Very new game CV handling**: Days ≤ 3 get minimal CV penalty (few data points = high variance naturally)
- **High velocity_trend leniency**: Established games with velocity_trend ≥ 2.5 get reduced recent3 penalties
- **Engagement-velocity coupling**: Engagement bonuses only apply when velocity_trend > 1.05 (established) or with higher thresholds for new games
- **Viral week velocity boost**: Extra multipliers for velocity_trend ≥ 2.5, 4.0

## Running

```bash
# Python (stdlib only)
python3 main.py < input.in > output.out

# TypeScript (Node.js 22)
npx tsx main.ts < input.in > output.out
# or compile first:
npx tsc main.ts && node main.js < input.in > output.out
```

## Determinism

The program is fully deterministic - no randomness, no external state, no timing dependencies. Two runs on the same input produce identical output.

## Practice Results (12/12 passing)

| Snapshot | Week Type | Breakouts | Score | Bar | Result |
|----------|-----------|-----------|-------|-----|--------|
| p01 | quiet | 2 | 0.5856 | 0.4 | ✅ |
| p02 | normal | 2 | 0.4125 | 0.4 | ✅ |
| p03 | normal | 3 | 0.6367 | 0.4 | ✅ |
| p04 | normal | 5 | 0.5785 | 0.4 | ✅ |
| p05 | normal | 4 | 0.4125 | 0.4 | ✅ |
| p06 | normal | 7 | 0.5395 | 0.4 | ✅ |
| p07 | normal | 4 | 0.7223 | 0.4 | ✅ |
| p08 | normal | 5 | 0.6267 | 0.4 | ✅ |
| p09 | viral | 16 | 0.6078 | 0.4 | ✅ |
| p10 | nothing | 0 | 1.0000 | 0.4 | ✅ |
| p11 | nothing | 0 | 1.0000 | 0.4 | ✅ |
| p12 | nothing | 0 | 1.0000 | 0.4 | ✅ |
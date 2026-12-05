#!/usr/bin/env python3
"""
Undervisited Radar: Rank the Next Roblox Breakout
Reads a snapshot from stdin, writes ranked game IDs to stdout
"""

import sys
import json
import math
from typing import List, Dict, Any


def compute_features(game: Dict[str, Any]) -> Dict[str, Any]:
    """Compute features from a game's daily visits and metadata."""
    d = game["daily_visits"]
    visits = game["visits"]
    favorites = game["favorites"]
    avg_session_min = game["avg_session_min"]
    days_since_release = game["days_since_release"]

    # Basic stats
    recent3 = sum(d[-3:]) / 3
    recent7 = sum(d[-7:]) / 7
    early7 = sum(d[:7]) / 7
    max_daily = max(d)

    # Find first non-zero day (release day)
    first_non_zero_idx = -1
    for i, v in enumerate(d):
        if v > 0:
            first_non_zero_idx = i
            break

    is_new = days_since_release < 14
    post_release_days = len(d) - first_non_zero_idx if first_non_zero_idx >= 0 else 0
    is_launch_phase = post_release_days < 7 and is_new

    # Spike detection: compare last 2 days to previous period
    last2 = (d[-2] + d[-1]) / 2 if len(d) >= 2 else d[-1] if d else 0

    if is_new and first_non_zero_idx >= 0:
        post_release = d[first_non_zero_idx:]
        if len(post_release) >= 7:
            prev5 = sum(post_release[-7:-2]) / 5
            spike_ratio = last2 / prev5 if prev5 > 0 else (10 if last2 > 0 else 1)
        else:
            prev3 = sum(d[-5:-2]) / 3
            spike_ratio = last2 / prev3 if prev3 > 0 else (5 if last2 > 0 else 1)
    else:
        prev5 = sum(d[7:12]) / 5
        spike_ratio = last2 / prev5 if prev5 > 0 else (10 if last2 > 0 else 1)

    # Spike penalty - NO penalty during launch phase (first 7 post-release days)
    # Launch growth is expected, not a suspicious spike
    if is_launch_phase:
        spike_penalty = 1.0
    else:
        if spike_ratio > 10:
            spike_penalty = 0.1
        elif spike_ratio > 5:
            spike_penalty = 0.2
        elif spike_ratio > 3:
            spike_penalty = 0.4
        elif spike_ratio > 2:
            spike_penalty = 0.7
        else:
            spike_penalty = 1.0

    # Consistency (coefficient of variation)
    if is_new and first_non_zero_idx >= 0:
        post_release = d[first_non_zero_idx:]
        last7post = post_release[-7:]
        mean7 = sum(last7post) / len(last7post)
        std7 = math.sqrt(sum((x - mean7) ** 2 for x in last7post) / len(last7post))
        cv7 = std7 / mean7 if mean7 > 0 else 0
    else:
        last7 = d[-7:]
        mean7 = sum(last7) / 7
        std7 = math.sqrt(sum((x - mean7) ** 2 for x in last7) / 7)
        cv7 = std7 / mean7 if mean7 > 0 else 0

    last3 = d[-3:]
    mean3 = sum(last3) / 3
    std3 = math.sqrt(sum((x - mean3) ** 2 for x in last3) / 3)
    cv3 = std3 / mean3 if mean3 > 0 else 0

    # Growth velocity trend
    if is_new and first_non_zero_idx >= 0:
        post_release = d[first_non_zero_idx:]
        mid = len(post_release) // 2
        first_half = post_release[:mid]
        second_half = post_release[mid:]
        first_avg = sum(first_half) / len(first_half) if first_half else 0
        second_avg = sum(second_half) / len(second_half) if second_half else 0
        velocity_trend = second_avg / first_avg if first_avg > 0 else (10 if second_avg > 0 else 1)
    else:
        velocity_trend = recent7 / early7 if early7 > 0 else (10 if recent7 > 0 else 1)

    # Linear growth slope (reliable only with >=7 post-release days)
    growth_slope = 0
    growth_slope_reliable = False
    growth_consistency = 0
    if first_non_zero_idx >= 0:
        post = d[first_non_zero_idx:]
        n = len(post)
        growth_slope_reliable = n >= 7
        if n >= 2:
            x = list(range(n))
            y = post
            sum_x = sum(x)
            sum_y = sum(y)
            sum_xy = sum(x[i] * y[i] for i in range(n))
            sum_xx = sum(xi * xi for xi in x)
            denom = n * sum_xx - sum_x * sum_x
            if denom != 0:
                growth_slope = (n * sum_xy - sum_x * sum_y) / denom

                # R-squared for growth consistency
                y_mean = sum_y / n
                ss_tot = sum((yi - y_mean) ** 2 for yi in y)
                ss_res = sum((y[i] - (growth_slope * x[i] + (sum_y - growth_slope * sum_x) / n)) ** 2 for i in range(n))
                growth_consistency = 1 - ss_res / ss_tot if ss_tot > 0 else 0

    # Acceleration: recent3 vs previous 3 days
    prev3 = sum(d[-6:-3]) / 3
    accel3 = recent3 - prev3

    # Engagement metrics
    fav_ratio = favorites / visits if visits > 0 else 0
    session = avg_session_min

    # Engagement score: favorites ratio (0.05=0.5, 0.1=1.0, 0.15=1.5) + session (10=0.5, 20=1.0, 30=1.5)
    engagement_score = min(fav_ratio * 10, 2) + min(session / 20, 1.5)

    return {
        "recent3": recent3,
        "recent7": recent7,
        "early7": early7,
        "spike_ratio": spike_ratio,
        "spike_penalty": spike_penalty,
        "cv7": cv7,
        "cv3": cv3,
        "velocity_trend": velocity_trend,
        "growth_slope": growth_slope,
        "growth_slope_reliable": growth_slope_reliable,
        "growth_consistency": growth_consistency,
        "accel3": accel3,
        "fav_ratio": fav_ratio,
        "session": session,
        "days": days_since_release,
        "visits": visits,
        "is_new": is_new,
        "post_release_days": post_release_days,
        "is_launch_phase": is_launch_phase,
        "engagement_score": engagement_score,
        "max_daily": max_daily,
    }


def detect_week_type(games: List[Dict[str, Any]]) -> str:
    """Detect the type of week from established games' platform trends."""
    established = [g for g in games if g["visits"] >= 25000]
    if not established:
        return "normal"

    # Determine the length of daily_visits (7 for example, 14 for hidden)
    n_days = len(established[0]["daily_visits"])
    daily_platform = [0.0] * n_days
    for g in established:
        for i, v in enumerate(g["daily_visits"]):
            daily_platform[i] += v

    early_avg = sum(daily_platform[:3]) / 3
    recent_avg = sum(daily_platform[-3:]) / 3
    trend = recent_avg / early_avg if early_avg > 0 else 1

    if trend < 0.92:
        return "nothing"
    elif trend < 1.02:
        return "quiet"
    elif trend < 1.20:
        return "normal"
    else:
        return "viral"


def score_game(game: Dict[str, Any], week_type: str) -> float:
    """Score a game based on its features and week type."""
    f = compute_features(game)
    cv = f["cv3"] if f["is_new"] else f["cv7"]
    is_very_new = f["days"] <= 3
    is_launch = f.get("is_launch_phase", False)

    # Baseline: small constant + minor velocity component
    score = 80.0 + min(f["recent7"], 300) * 0.25

    # Hard filters
    score *= f["spike_penalty"]

    # CV penalty - much lighter for very new games (they naturally have high variance)
    if is_very_new:
        # Very new games: almost no CV penalty, they have few data points
        if cv > 2.0:
            score *= 0.7
        elif cv > 1.5:
            score *= 0.85
        elif cv > 1.0:
            score *= 0.95
    elif f["is_new"]:
        # New games (4-13 days): moderate CV penalty
        if cv > 1.0:
            score *= 0.5
        elif cv > 0.7:
            score *= 0.7
        elif cv > 0.5:
            score *= 0.85
        elif cv < 0.25:
            score *= 1.1
    else:
        # Established games: standard CV penalty
        if cv > 1.0:
            score *= 0.3
        elif cv > 0.7:
            score *= 0.5
        elif cv > 0.5:
            score *= 0.7
        elif cv < 0.25:
            score *= 1.1

    # Recent3 thresholds - must have meaningful recent activity
    # For established games with high velocity trend, be more lenient
    high_vt_established = not f["is_new"] and f["velocity_trend"] >= 2.5
    if f["recent3"] < 50:
        score *= 0.1
    elif f["recent3"] < 100:
        score *= 0.2
    elif f["recent3"] < 200:
        score *= 0.4
    elif f["recent3"] < 300:
        score *= 0.8 if high_vt_established else 0.6
    elif f["recent3"] < 400:
        score *= 0.9 if high_vt_established else 0.8

    # Acceleration penalties
    if f["accel3"] < -200:
        score *= 0.3
    elif f["accel3"] < -50:
        score *= 0.6

    # Old established games with no growth
    if not f["is_new"] and f["days"] > 90 and f["velocity_trend"] < 1.1:
        score *= 0.4
    if not f["is_new"] and f["days"] > 150:
        score *= 0.5

    # Near 25k ceiling with no growth
    if f["visits"] > 22000 and f["velocity_trend"] < 1.05:
        score *= 0.4

    # Growth trajectory (primary multiplier for established games)
    if not f["is_new"]:
        if f["velocity_trend"] >= 2.0:
            score *= 1.5
        elif f["velocity_trend"] >= 1.5:
            score *= 1.3
        elif f["velocity_trend"] >= 1.2:
            score *= 1.15
        elif f["velocity_trend"] >= 1.05:
            score *= 1.05
        elif f["velocity_trend"] < 1.0:
            score *= 0.5

    if f["growth_slope_reliable"] and f["growth_slope"] > 0:
        if f["growth_slope"] > 100:
            score *= 1.4
        elif f["growth_slope"] > 50:
            score *= 1.25
        elif f["growth_slope"] > 20:
            score *= 1.15
        elif f["growth_slope"] > 5:
            score *= 1.05

    # Growth consistency bonus
    if f["growth_slope_reliable"] and f["growth_consistency"] > 0.7 and f["growth_slope"] > 0:
        score *= 1.1

    if f["accel3"] > 200:
        score *= 1.15
    elif f["accel3"] > 50:
        score *= 1.05

    # Engagement
    if f["is_new"]:
        # New games: engagement is primary signal (cap at 1.5x for very new, 1.4x for older new)
        cap = 1.5 if f["days"] <= 7 else 1.4
        if f["engagement_score"] >= 2.0:
            score *= cap
        elif f["engagement_score"] >= 1.5:
            score *= min(1.4, cap)
        elif f["engagement_score"] >= 1.0:
            score *= 1.25
        elif f["engagement_score"] >= 0.5:
            score *= 1.1
        # Extra session bonus
        if f["session"] > 20 and f["fav_ratio"] > 0.04:
            score *= 1.1
        if f["session"] > 15 and f["fav_ratio"] > 0.05:
            score *= 1.05
    else:
        # Established: engagement amplifies growth
        if f["velocity_trend"] > 1.05:
            if f["engagement_score"] >= 2.0:
                score *= 1.3
            elif f["engagement_score"] >= 1.5:
                score *= 1.2
            elif f["engagement_score"] >= 1.0:
                score *= 1.1
            elif f["engagement_score"] >= 0.5:
                score *= 1.05

    # New game specific
    if f["is_new"]:
        # Strong steady launch: consistent velocity + positive trend + engagement
        # Require higher velocity_trend for the bonus
        if f["recent3"] > 400 and cv < 0.3 and f["velocity_trend"] > 1.2 and f["engagement_score"] >= 1.0:
            score *= 1.3
        elif f["recent3"] > 200 and cv < 0.4 and f["velocity_trend"] > 1.15 and f["engagement_score"] >= 0.8:
            score *= 1.15
        elif f["recent3"] > 100 and cv < 0.5 and f["velocity_trend"] > 1.1:
            score *= 1.05

        # Declining early trend but strong engagement + high recent3 = staying power
        # Don't penalize launch-phase games with declining trend if they have high engagement
        if f["velocity_trend"] < 1.0 and f["engagement_score"] >= 1.2:
            if is_launch and f["recent3"] > 500:
                score *= 1.3  # Boost for launch-phase with high engagement
            else:
                score *= 1.2
        # Reduce engagement bonus for new games with flat/declining trend
        elif f["velocity_trend"] < 1.15:
            # Cap engagement bonus for non-growing new games
            pass  # Engagement already applied above, but we don't add extra

    # Recency
    if f["days"] <= 7:
        score *= 1.1
    elif f["days"] <= 14:
        score *= 1.05
    elif f["days"] <= 30:
        score *= 1.02

    # Week-type adjustments
    if week_type == "viral":
        # Viral week: reward growth, heavily penalize declining trends
        if f["recent3"] > 100:
            score *= 1.15
        if not f["is_new"] and f["velocity_trend"] > 1.0:
            score *= 1.1
        if f["is_new"]:
            score *= 1.1
        if f["engagement_score"] >= 1.0:
            score *= 1.1
        # Heavy penalty for declining trends in viral week
        if f["velocity_trend"] < 1.0:
            score *= 0.3
        # Very new games with high velocity trend get extra boost
        if f["is_new"] and f["velocity_trend"] >= 3.0:
            score *= 1.5  # Increased from 1.3
        # Viral week: boost high velocity trend games aggressively
        if f["velocity_trend"] >= 4.0:
            score *= 1.3
        elif f["velocity_trend"] >= 2.5:
            score *= 1.2
        elif f["velocity_trend"] >= 1.5:
            score *= 1.1

    elif week_type == "normal":
        if not f["is_new"]:
            if f["velocity_trend"] >= 3.0:
                score *= 1.5
            elif f["velocity_trend"] >= 2.5:
                score *= 1.4
            elif f["velocity_trend"] >= 2.0:
                score *= 1.25
            elif f["velocity_trend"] >= 1.5:
                score *= 1.15
            elif f["velocity_trend"] >= 1.3:
                score *= 1.1
        if f["growth_slope_reliable"] and f["growth_slope"] > 20:
            score *= 1.05
        # Penalize declining trends
        if f["velocity_trend"] < 1.0:
            score *= 0.6
        # Reduce engagement bonus for established games with low engagement
        elif f["velocity_trend"] > 1.05 and f["engagement_score"] < 0.8:
            score *= 0.9

    elif week_type == "quiet":
        # Heavy penalty for low velocity
        if f["recent3"] < 400:
            score *= 0.5
        if f["recent3"] < 300:
            score *= 0.25
        if f["recent3"] < 200:
            score *= 0.1
        # Penalize flat/declining trend heavily in quiet weeks
        if not f["is_new"] and f["velocity_trend"] < 1.2:
            score *= 0.4
        # New game declining trend penalty ONLY if engagement not high enough
        if f["is_new"] and f["velocity_trend"] < 1.0 and f["engagement_score"] < 1.2:
            score *= 0.5
        # Strong growth bonus in quiet weeks - ONLY with decent engagement
        if not f["is_new"] and f["velocity_trend"] >= 2.0 and f["engagement_score"] >= 1.0:
            score *= 1.5
        if f["growth_slope_reliable"] and f["growth_slope"] > 50 and f["engagement_score"] >= 1.0:
            score *= 1.3
        # Engagement critical in quiet weeks
        if f["engagement_score"] >= 1.5:
            score *= 1.3
        elif f["engagement_score"] >= 1.0:
            score *= 1.15
        # New games need strong signals - but launch-phase games with high recent3 get a pass
        if f["is_new"]:
            if f["recent3"] < 500 and not is_launch:
                score *= 0.5
            if f["engagement_score"] < 1.0 and not is_launch:
                score *= 0.5

    return max(0.0, score)


def main() -> None:
    input_text = sys.stdin.read().strip()
    if not input_text:
        print(json.dumps({"ranked": []}))
        return

    snapshot = json.loads(input_text)
    week_type = detect_week_type(snapshot["games"])

    # Filter eligible games (visits < 25000)
    eligible = [g for g in snapshot["games"] if g["visits"] < 25000]

    # Score each eligible game
    scored = []
    for game in eligible:
        s = score_game(game, week_type)
        scored.append({"id": game["id"], "score": s})

    # Sort by score descending
    scored.sort(key=lambda x: x["score"], reverse=True)

    # Determine max picks and threshold based on week type
    if week_type == "nothing":
        max_picks = 0
        threshold = float("inf")
    elif week_type == "quiet":
        max_picks = 4
        threshold = 250
    elif week_type == "normal":
        max_picks = 8
        threshold = 220
    elif week_type == "viral":
        max_picks = 10
        threshold = 100  # Lowered back to 100 to catch more viral breakouts
    else:
        max_picks = 10
        threshold = 150

    # Filter by threshold and take top max_picks
    filtered = [s for s in scored if s["score"] >= threshold]
    picks = [s["id"] for s in filtered[:max_picks]]

    print(json.dumps({"ranked": picks}))


if __name__ == "__main__":
    main()
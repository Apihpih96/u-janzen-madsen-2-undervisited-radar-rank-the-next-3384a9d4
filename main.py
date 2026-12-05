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
    # Launched during snapshot: first week (7 days) are all zeros
    launched_during_snapshot = first_non_zero_idx >= 7
    # Launch phase: at least 4 days of post-release data AND some pre-release history (early7 > 0)
    is_launch_phase = post_release_days >= 4 and post_release_days < 7 and is_new and early7 > 0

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

    # Spike penalty - NO penalty during launch phase
    # For launched_during_snapshot, compute spike within post-release data
    if is_launch_phase:
        spike_penalty = 1.0
    elif launched_during_snapshot:
        # Check for spike in post-release data (last 2 vs previous)
        post_release = d[first_non_zero_idx:]
        if len(post_release) >= 4:
            last2_post = (post_release[-2] + post_release[-1]) / 2
            prev_post = sum(post_release[-4:-2]) / 2
            post_spike_ratio = last2_post / prev_post if prev_post > 0 else 1
            if post_spike_ratio > 5:
                spike_penalty = 0.15
            elif post_spike_ratio > 3:
                spike_penalty = 0.3
            elif post_spike_ratio > 2:
                spike_penalty = 0.5
            else:
                spike_penalty = 1.0
        else:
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
        # For launched_during_snapshot games with enough post-release data, exclude first day (launch spike)
        if launched_during_snapshot and len(post_release) >= 4:
            # Use post-release data from day 1 onwards (skip launch spike)
            trend_data = post_release[1:]
            if len(trend_data) >= 3:
                mid = len(trend_data) // 2
                first_half = trend_data[:mid]
                second_half = trend_data[mid:]
                first_avg = sum(first_half) / len(first_half) if first_half else 0
                second_avg = sum(second_half) / len(second_half) if second_half else 0
                velocity_trend = second_avg / first_avg if first_avg > 0 else 1.0
            elif len(trend_data) >= 2:
                velocity_trend = trend_data[-1] / trend_data[0] if trend_data[0] > 0 else 1.0
            else:
                velocity_trend = 1.0
        elif len(post_release) >= 4:
            mid = len(post_release) // 2
            first_half = post_release[:mid]
            second_half = post_release[mid:]
            first_avg = sum(first_half) / len(first_half) if first_half else 0
            second_avg = sum(second_half) / len(second_half) if second_half else 0
            velocity_trend = second_avg / first_avg if first_avg > 0 else (10 if second_avg > 0 else 1)
        else:
            # Too little post-release data
            if early7 > 0:
                velocity_trend = recent7 / early7
            else:
                # Launched during snapshot with very little data: neutral
                velocity_trend = 1.0
    else:
        velocity_trend = recent7 / early7 if early7 > 0 else (10 if recent7 > 0 else 1)

    # Cap velocity trend if spike detected (spike inflates trend)
    # Apply cap for ANY spike penalty, more aggressive cap
    if spike_penalty < 1.0:
        velocity_trend = min(velocity_trend, 1.5)

    # Linear growth slope (reliable only with >=7 post-release days)
    # For launched_during_snapshot, compute slope excluding first day (launch spike)
    growth_slope = 0
    growth_slope_reliable = False
    growth_consistency = 0
    if first_non_zero_idx >= 0:
        post = d[first_non_zero_idx:]
        # For launched_during_snapshot, exclude first day for slope calculation
        if launched_during_snapshot and len(post) >= 3:
            post = post[1:]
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

    # Feasibility: projected visits in 30 days at current trajectory
    # For launched_during_snapshot games with < 4 days data, use recent3 (not peak) for conservative estimate
    if launched_during_snapshot and post_release_days < 4:
        # Conservative: use recent3 which averages the available days
        projected_30d = visits + 30 * recent3
    elif is_new:
        projected_30d = visits + 30 * recent3
        # Also consider acceleration: if accel3 > 0, growth is accelerating
        if accel3 > 0 and growth_slope_reliable and growth_slope > 0:
            projected_30d = visits + 30 * recent3 + 0.5 * 30 * 30 * growth_slope
    else:
        projected_30d = visits + 30 * recent7
        if growth_slope_reliable and growth_slope > 0:
            projected_30d = visits + 30 * recent7 + 0.5 * 30 * 30 * growth_slope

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
        "launched_during_snapshot": launched_during_snapshot,
        "engagement_score": engagement_score,
        "max_daily": max_daily,
        "projected_30d": projected_30d,
    }


def detect_week_type(games: List[Dict[str, Any]]) -> str:
    """Detect the type of week from established games' platform trends."""
    established = [g for g in games if g["visits"] >= 25000]
    if not established:
        return "normal"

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
    launched_during = f.get("launched_during_snapshot", False)
    post_release_days = f.get("post_release_days", 0)

    vt = f["velocity_trend"]
    recent3 = f["recent3"]
    recent7 = f["recent7"]
    eng = f["engagement_score"]
    visits = f["visits"]
    days = f["days"]
    projected = f["projected_30d"]
    growth_slope = f["growth_slope"]
    growth_slope_reliable = f["growth_slope_reliable"]
    spike_penalty = f["spike_penalty"]

    # === BASELINE: Velocity trend tiers ===
    if vt >= 4.0:
        score = 250
    elif vt >= 3.0:
        score = 200
    elif vt >= 2.5:
        score = 170
    elif vt >= 2.0:
        score = 140
    elif vt >= 1.5:
        score = 115
    elif vt >= 1.2:
        score = 95
    elif vt >= 1.0:
        score = 80
    elif vt >= 0.8:
        score = 65
    else:
        score = 50

    # Add recent3 component (absolute volume matters for breakout potential)
    if recent3 >= 1000:
        score += 100
    elif recent3 >= 500:
        score += 65
    elif recent3 >= 300:
        score += 40
    elif recent3 >= 200:
        score += 25
    elif recent3 >= 100:
        score += 15
    elif recent3 >= 50:
        score += 8
    else:
        score += 3

    # === HARD FILTERS ===
    score *= spike_penalty

    # CV penalty - stronger for established games
    if is_very_new:
        # Very new games: CV is noisy, be lenient
        if cv > 2.0:
            score *= 0.6
        elif cv > 1.5:
            score *= 0.8
    elif f["is_new"]:
        # New games (4-13 days): moderate CV penalty
        if cv > 1.5:
            score *= 0.4
        elif cv > 1.0:
            score *= 0.6
        elif cv > 0.7:
            score *= 0.8
        elif cv > 0.5:
            score *= 0.9
    else:
        # Established games: CV is a strong negative signal
        if cv > 1.5:
            score *= 0.1
        elif cv > 1.0:
            score *= 0.25
        elif cv > 0.7:
            score *= 0.5
        elif cv > 0.5:
            score *= 0.75

    # Recent3 penalty - only for extremely low activity
    if recent3 < 30:
        score *= 0.15
    elif recent3 < 50:
        score *= 0.3
    elif recent3 < 80:
        score *= 0.55

    # Acceleration penalties (sharp declines)
    if f["accel3"] < -300:
        score *= 0.3
    elif f["accel3"] < -100:
        score *= 0.6

    # Old established games with no growth
    if not f["is_new"] and days > 90 and vt < 1.05:
        score *= 0.25
    if not f["is_new"] and days > 150:
        score *= 0.35

    # === GROWTH TRAJECTORY BONUSES ===
    # Extra bonus for high velocity trend (beyond baseline) - established games
    if not f["is_new"]:
        if vt >= 5.0:
            score *= 1.25
        elif vt >= 3.0:
            score *= 1.15
        elif vt >= 2.0:
            score *= 1.08

    if growth_slope_reliable and growth_slope > 0:
        if growth_slope > 100:
            score *= 1.18
        elif growth_slope > 50:
            score *= 1.12
        elif growth_slope > 20:
            score *= 1.07
        elif growth_slope > 5:
            score *= 1.03

    # Growth consistency bonus
    if growth_slope_reliable and f["growth_consistency"] > 0.7 and growth_slope > 0:
        score *= 1.08

    # Acceleration bonus
    if f["accel3"] > 200:
        if f["is_new"] or cv < 1.0:
            score *= 1.08
    elif f["accel3"] > 50:
        if f["is_new"] or cv < 1.0:
            score *= 1.04

    # === ENGAGEMENT (modulated by growth and week type) ===
    if f["is_new"]:
        if eng >= 2.5:
            score *= 1.45
        elif eng >= 2.0:
            score *= 1.35
        elif eng >= 1.5:
            score *= 1.25
        elif eng >= 1.0:
            score *= 1.12
        elif eng >= 0.7:
            score *= 1.05
    else:
        # For established games, engagement only helps if there's meaningful growth
        if vt >= 1.5:
            if eng >= 2.0:
                score *= 1.2
            elif eng >= 1.5:
                score *= 1.12
            elif eng >= 1.0:
                score *= 1.06
        elif vt >= 1.2:
            if eng >= 1.5:
                score *= 1.08
            elif eng >= 1.0:
                score *= 1.04
        # If declining, engagement doesn't help
        elif vt < 1.0 and eng >= 1.5:
            score *= 1.03

    # Extra session bonus for high engagement
    if f["session"] > 25 and f["fav_ratio"] > 0.05:
        score *= 1.04
    elif f["session"] > 15 and f["fav_ratio"] > 0.04:
        score *= 1.02

    # === NEW GAME SPECIFIC ===
    if f["is_new"]:
        # Launch phase games with good trend get boost
        if is_launch:
            if vt >= 3.0:
                score *= 1.35
            elif vt >= 2.0:
                score *= 1.2
            elif vt >= 1.5:
                score *= 1.1

        # Launched during snapshot: be conservative for < 4 days post-release
        elif launched_during:
            if post_release_days < 4:
                # Very early launch: require vt > 1.2 for any bonus, strongly penalize flat trend
                if vt > 1.2 and recent3 >= 500 and eng >= 1.0:
                    score *= 1.15
                elif vt > 1.2 and recent3 >= 300 and eng >= 1.0:
                    score *= 1.08
                elif vt > 1.2 and recent3 >= 200:
                    score *= 1.03
                elif recent3 >= 500 and eng >= 1.0:
                    score *= 1.03
                elif recent3 >= 300 and eng >= 1.0:
                    score *= 1.01
                # Strongly penalize flat or declining trend (vt <= 1.2) - launch spike settling
                elif vt <= 1.2:
                    score *= 0.3
            else:
                # 4+ days post-release: growth slope becomes meaningful (only if reliable)
                if growth_slope_reliable and growth_slope > 0 and recent3 >= 500 and eng >= 1.0:
                    score *= 1.2
                elif growth_slope_reliable and growth_slope > 0 and recent3 >= 300 and eng >= 1.0:
                    score *= 1.12
                elif growth_slope_reliable and growth_slope > 0 and recent3 >= 200:
                    score *= 1.05
                elif recent3 >= 500 and eng >= 1.0:
                    score *= 1.08
                elif recent3 >= 300 and eng >= 1.0:
                    score *= 1.04
                elif recent3 >= 200:
                    score *= 1.01
                # Penalize negative growth slope only if reliable
                elif growth_slope < 0 and growth_slope_reliable:
                    score *= 0.4

        # New games with high velocity trend
        elif vt >= 4.0:
            score *= 1.25
        elif vt >= 3.0:
            score *= 1.15
        elif vt >= 2.0:
            score *= 1.08

        # Declining trend but high engagement + decent recent3 = staying power
        if vt < 1.0 and eng >= 1.5 and recent3 > 100:
            score *= 1.12

        # Very new games (<=3 days) with high engagement get small boost
        if is_very_new and eng >= 1.5:
            score *= 1.08

    # === RECENCY (small bonus for newer games) ===
    if days <= 7:
        score *= 1.06
    elif days <= 14:
        score *= 1.03
    elif days <= 30:
        score *= 1.01

    # === FEASIBILITY: Projected visits - moderate adjustment ===
    # Breakouts often accelerate beyond projection, so only penalize if NO strong growth signals
    has_strong_growth = (vt >= 1.5) or (growth_slope_reliable and growth_slope > 10)

    if launched_during:
        # Launched during snapshot: less history, be generous
        if projected < 20000:
            score *= 0.5
        elif projected < 40000:
            score *= 0.7
        elif projected < 70000:
            score *= 0.9
        elif projected >= 100000:
            score *= 1.1
    else:
        # Established or new (not launched during snapshot)
        if projected < 30000:
            score *= 0.4 if not has_strong_growth else 0.7
        elif projected < 50000:
            score *= 0.5 if not has_strong_growth else 0.8
        elif projected < 80000:
            score *= 0.7 if not has_strong_growth else 0.95
        elif projected >= 100000:
            score *= 1.1

    # Special case: near ceiling (visits > 22000) with insufficient projected growth
    # Penalize unless there's strong reliable growth
    if visits > 22000 and projected < 100000:
        if not (growth_slope_reliable and growth_slope > 5):
            score *= 0.6

    # === WEEK-TYPE ADJUSTMENTS ===
    if week_type == "viral":
        # Viral week: many breakouts, reward growth and engagement broadly
        if vt >= 3.0:
            score *= 1.3
        elif vt >= 2.0:
            score *= 1.18
        elif vt >= 1.5:
            score *= 1.1
        if eng >= 1.5:
            score *= 1.2
        elif eng >= 1.0:
            score *= 1.1
        if f["is_new"] and vt >= 2.0:
            score *= 1.2
        # Penalize declining trends only if low engagement
        if vt < 1.0 and eng < 1.0:
            score *= 0.5
        # Boost all new games in viral weeks
        if f["is_new"]:
            score *= 1.1
        # Boost for high recent3
        if recent3 >= 500:
            score *= 1.15
        elif recent3 >= 300:
            score *= 1.08

    elif week_type == "normal":
        # Normal week: reward credible growth, moderate engagement bonus
        if not f["is_new"] and vt >= 2.5:
            score *= 1.15
        elif not f["is_new"] and vt >= 1.5:
            score *= 1.08
        if growth_slope_reliable and growth_slope > 20:
            score *= 1.05
        if eng >= 1.5:
            score *= 1.1
        elif eng >= 1.0:
            score *= 1.05
        # Penalize declining trends
        if vt < 1.0:
            score *= 0.65
        # Penalize established games with high engagement but low growth
        if not f["is_new"] and eng >= 2.0 and vt < 1.5:
            score *= 0.6

    elif week_type == "quiet":
        # Quiet week: few breakouts, need high absolute volume + engagement + credible growth
        # Reward high recent3 with decent trend
        if recent3 >= 1000 and vt >= 1.0:
            score *= 1.3
        elif recent3 >= 500 and vt >= 1.0:
            score *= 1.15
        elif recent3 >= 300 and vt >= 1.0:
            score *= 1.07

        # High-volume established games with declining trend: penalty based on engagement
        if not f["is_new"] and recent3 >= 300 and vt < 1.0:
            if eng >= 1.5:
                score *= 0.8
            elif eng >= 1.0:
                score *= 0.6
            else:
                score *= 0.4

        # New games in quiet week: reward high recent3 + engagement even with flat trend
        # This catches games like g91975 that have high volume but flat/declining snapshot trend
        if f["is_new"] and recent3 >= 800 and eng >= 1.2:
            score *= 1.3
        elif f["is_new"] and recent3 >= 500 and eng >= 1.0:
            score *= 1.15
        elif f["is_new"] and vt < 1.0:
            if eng >= 1.5 and recent3 > 200:
                score *= 1.08
            elif eng < 1.0:
                score *= 0.4

        # Strong growth bonus in quiet weeks - but only for games with credible growth
        if not f["is_new"] and vt >= 2.0 and eng >= 1.0 and cv < 1.0:
            score *= 1.2
        if growth_slope_reliable and growth_slope > 50 and eng >= 1.0 and cv < 1.0:
            score *= 1.15

        # Engagement critical in quiet weeks
        if eng >= 2.0:
            score *= 1.25
        elif eng >= 1.5:
            score *= 1.15
        elif eng >= 1.0:
            score *= 1.08

        # Penalize launched_during games with flat trend in quiet weeks
        # But NOT if they have high recent3 + engagement (could be breakout like g91975)
        if launched_during and vt <= 1.2:
            if not (recent3 >= 800 and eng >= 1.2):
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

    # Determine max picks and threshold based on week type (per competition spec)
    if week_type == "nothing":
        max_picks = 0
        threshold = float("inf")
    elif week_type == "quiet":
        max_picks = 4
        threshold = 250
    elif week_type == "normal":
        max_picks = 8
        threshold = 200
    elif week_type == "viral":
        max_picks = 10
        threshold = 100
    else:
        max_picks = 10
        threshold = 200

    # Filter by threshold and take top max_picks
    filtered = [s for s in scored if s["score"] >= threshold]
    picks = [s["id"] for s in filtered[:max_picks]]

    print(json.dumps({"ranked": picks}))


if __name__ == "__main__":
    main()
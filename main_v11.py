#!/usr/bin/env python3
"""
Undervisited Radar: Rank the Next Roblox Breakout

Reads a JSON snapshot of Roblox game records from stdin and writes a ranked
shortlist of game IDs (visits < 25,000) most likely to exceed 100,000 visits
within 30 days.
"""

import sys
import json
import math
from typing import List, Dict, Any


def compute_features(game: Dict[str, Any]) -> Dict[str, float]:
    """Extract predictive features from a game's snapshot data."""
    d = game["daily_visits"]  # 14 days (or 7 in example), oldest first
    # Pad to 14 days if needed (example has 7)
    if len(d) < 14:
        d = [0] * (14 - len(d)) + d
    visits = game["visits"]
    favorites = game["favorites"]
    avg_session = game["avg_session_min"]
    days_since_release = game["days_since_release"]

    # Basic stats
    recent3 = sum(d[-3:]) / 3
    recent7 = sum(d[-7:]) / 7
    early7 = sum(d[:7]) / 7
    total_recent14 = sum(d)

    # Find first non-zero day (game launch)
    first_nonzero = next((i for i, v in enumerate(d) if v > 0), -1)
    post_release_days = len(d) - first_nonzero if first_nonzero >= 0 else 0
    is_new = days_since_release < 14

    # Spike detection: compare last 2 days to previous period
    last2_avg = (d[-1] + d[-2]) / 2 if len(d) >= 2 else d[-1]

    if is_new and first_nonzero >= 0:
        post = d[first_nonzero:]
        if len(post) >= 7:
            prev5 = sum(post[-7:-2]) / 5
        elif len(post) >= 5:
            prev5 = sum(post[-5:-2]) / 3
        else:
            prev5 = last2_avg
    else:
        prev5 = sum(d[7:12]) / 5 if len(d) >= 12 else 1

    spike_ratio = last2_avg / prev5 if prev5 > 0 else (10 if last2_avg > 0 else 1)

    # Reference-style spike ratio (last 2 vs prev 5 of full 14-day window)
    ref_last2 = (d[-1] + d[-2]) / 2
    ref_prev5 = sum(d[-7:-2]) / 5
    ref_spike_ratio = ref_last2 / ref_prev5 if ref_prev5 > 0 else (10 if ref_last2 > 0 else 1)

    # Consistency (coefficient of variation)
    def cv(values: List[int]) -> float:
        if not values:
            return 0.0
        mean = sum(values) / len(values)
        if mean == 0:
            return 0.0
        std = math.sqrt(sum((x - mean) ** 2 for x in values) / len(values))
        return std / mean

    if is_new and first_nonzero >= 0:
        post = d[first_nonzero:]
        cv7 = cv(post[-7:])
        cv3 = cv(post[-3:]) if len(post) >= 3 else cv(post)
    else:
        cv7 = cv(d[-7:])
        cv3 = cv(d[-3:])

    # Growth velocity trend (ONLY reliable for games with >=7 post-release days)
    velocity_trend = 1.0
    velocity_trend_reliable = False
    if is_new and first_nonzero >= 0:
        post = d[first_nonzero:]
        if len(post) >= 7:
            velocity_trend_reliable = True
            mid = len(post) // 2
            first_half = post[:mid]
            second_half = post[mid:]
            first_avg = sum(first_half) / len(first_half) if first_half else 0
            second_avg = sum(second_half) / len(second_half) if second_half else 0
            velocity_trend = second_avg / first_avg if first_avg > 0 else (10 if second_avg > 0 else 1)
        else:
            velocity_trend = 1.0  # Unreliable - neutral
    else:
        velocity_trend_reliable = True
        velocity_trend = recent7 / early7 if early7 > 0 else (10 if recent7 > 0 else 1)

    # Linear growth slope (reliable only with enough post-release data)
    growth_slope = 0.0
    growth_slope_reliable = False
    if first_nonzero >= 0:
        post = d[first_nonzero:]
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

    # Acceleration (recent3 vs previous 3 days)
    prev3 = sum(d[-6:-3]) / 3 if len(d) >= 6 else 0
    accel3 = recent3 - prev3

    # Engagement signals
    fav_ratio = favorites / visits if visits > 0 else 0
    # Reference-style engagement score
    engagement_score = min(fav_ratio * 20, 3) + min(avg_session / 20, 1.5)

    # First/last week for established games
    first_week = sum(d[:7])
    last_week = sum(d[7:14])

    # Spike pattern detection: single huge day surrounded by low days
    spike_pattern = False
    if len(d) >= 7:
        last7 = d[-7:]
        max_day = max(last7)
        mean_others = (sum(last7) - max_day) / 6
        if max_day > 5 * mean_others and max_day > 500:
            spike_pattern = True

    # Single-day spike ratio (max day / mean of other 6 in last 7)
    single_day_spike = 0.0
    if len(d) >= 7:
        last7 = d[-7:]
        max_day = max(last7)
        mean_others = (sum(last7) - max_day) / 6
        single_day_spike = max_day / mean_others if mean_others > 0 else 0

    # Retention rate: recent activity / total visits
    retention_rate = recent3 / visits if visits > 0 else 0

    return {
        "recent3": recent3,
        "recent7": recent7,
        "early7": early7,
        "spike_ratio": spike_ratio,
        "ref_spike_ratio": ref_spike_ratio,
        "cv7": cv7,
        "cv3": cv3,
        "velocity_trend": velocity_trend,
        "velocity_trend_reliable": velocity_trend_reliable,
        "growth_slope": growth_slope,
        "growth_slope_reliable": growth_slope_reliable,
        "accel3": accel3,
        "fav_ratio": fav_ratio,
        "session": avg_session,
        "days": days_since_release,
        "visits": visits,
        "is_new": is_new,
        "post_release_days": post_release_days,
        "engagement_score": engagement_score,
        "first_week": first_week,
        "last_week": last_week,
        "spike_pattern": spike_pattern,
        "single_day_spike": single_day_spike,
        "retention_rate": retention_rate,
    }


def detect_week_type(games: List[Dict[str, Any]]) -> str:
    """Detect the week type from platform-wide established game trends."""
    established = [g for g in games if g["visits"] >= 25000]
    if not established:
        return "normal"

    max_len = max(len(g["daily_visits"]) for g in established)
    daily_platform = [0.0] * max_len
    for g in established:
        dv = g["daily_visits"]
        offset = max_len - len(dv)
        for i, v in enumerate(dv):
            daily_platform[offset + i] += v

    period = max(3, max_len // 4)
    early_avg = sum(daily_platform[:period]) / period
    recent_avg = sum(daily_platform[-period:]) / period
    trend = recent_avg / early_avg if early_avg > 0 else 1.0

    if trend < 0.92:
        return "nothing"
    elif trend < 1.02:
        return "quiet"
    elif trend < 1.20:
        return "normal"
    else:
        return "viral"


def score_game(game: Dict[str, Any], week_type: str) -> float:
    """Compute a breakout probability score for a game."""
    f = compute_features(game)

    # === DETECT SPECIAL PATTERNS EARLY ===
    # Slow burn: established game with high engagement, flat velocity, LOW current activity, loyal community
    # REQUIRES: decent retention rate (community actually active), not just high fav_ratio
    is_slow_burn = (not f["is_new"] and f["days"] > 50 and f["engagement_score"] >= 1.6 and
                    f["fav_ratio"] > 0.05 and f["recent3"] < 150 and
                    f["velocity_trend"] >= 0.95 and f["velocity_trend"] <= 1.15 and
                    f["retention_rate"] >= 0.05)

    # Near-cap steady grower: visits > 20k, vt 1.05-1.2 (slow but steady), low CV, positive slope, days > 30
    is_near_cap_steady = (not f["is_new"] and f["visits"] > 20000 and f["velocity_trend_reliable"] and
                          f["velocity_trend"] >= 1.05 and f["velocity_trend"] <= 1.2 and
                          f["cv7"] < 0.25 and f["growth_slope_reliable"] and f["growth_slope"] > 0 and
                          f["days"] > 30)

    # High engagement retention signal (for new games with declining slope)
    has_strong_retention = (f["engagement_score"] >= 2.0 and f["fav_ratio"] >= 0.06 and f["session"] >= 10)

    # Late bloomer: near cap, low velocity trend, but positive acceleration
    is_late_bloomer = (not f["is_new"] and f["visits"] > 20000 and
                       f["velocity_trend_reliable"] and f["velocity_trend"] < 1.2 and
                       f["accel3"] > 50 and f["retention_rate"] > 0.01)

    # Day-1/2 launch: brand new game with very high retention
    is_day1_launch = (f["is_new"] and f["days"] <= 2 and f["retention_rate"] >= 0.25 and f["recent3"] > 200)

    # === BASE SCORE ===
    if is_slow_burn:
        score = 150.0 + f["engagement_score"] * 120 + f["fav_ratio"] * 800 + min(f["recent7"], 200) * 0.2
    elif f["is_new"] and f["post_release_days"] < 7:
        # For very new games: base score from recent activity + engagement ONLY
        # No velocity/slope bonuses - they're unreliable
        # CAP recent3 contribution to avoid false positives from spikes
        score = 50.0 + min(f["recent3"], 500) * 0.3
        # Engagement bonus for new games with little data - CAP at 1.15x
        if f["engagement_score"] >= 2.0:
            score *= 1.15
        elif f["engagement_score"] >= 1.5:
            score *= 1.1
        elif f["engagement_score"] >= 1.0:
            score *= 1.05
        # Session bonus
        if f["session"] > 20 and f["fav_ratio"] > 0.05:
            score *= 1.05
    else:
        score = 50.0 + min(f["recent7"], 500) * 0.3

    # === SPIKE PENALTY (reference-style) ===
    sr = f["ref_spike_ratio"]
    if sr > 10: spike_penalty = 0.15
    elif sr > 5: spike_penalty = 0.3
    elif sr > 3: spike_penalty = 0.6
    elif sr > 2: spike_penalty = 0.85
    elif sr < 0.8: spike_penalty = 0.5  # Sharp decline
    elif sr < 0.95: spike_penalty = 0.8  # Mild decline
    else: spike_penalty = 1.0

    # Softer spike penalty for very new games with strong retention
    if f["is_new"] and f["post_release_days"] < 7 and spike_penalty < 1.0:
        if has_strong_retention:
            spike_penalty = 0.9 + (spike_penalty - 0.5) * 0.2  # Much softer
        elif is_day1_launch:
            spike_penalty = 1.0  # Day-1 spike is NOT a penalty - it's launch!
        else:
            spike_penalty = 0.85 + (spike_penalty - 0.7) * 0.5  # Moderately softer
    score *= spike_penalty

    # === SINGLE-DAY SPIKE PATTERN PENALTY ===
    if f["spike_pattern"]:
        score *= 0.3  # Heavy penalty for single-day spikes
    elif f["single_day_spike"] > 8:
        score *= 0.4
    elif f["single_day_spike"] > 5:
        score *= 0.6

    # === CONSISTENCY PENALTY ===
    cv = f["cv3"] if f["is_new"] else f["cv7"]
    if cv > 1.0: score *= 0.2
    elif cv > 0.7: score *= 0.35
    elif cv > 0.5: score *= 0.55
    elif cv < 0.25: score *= 1.1

    # === MINIMUM ACTIVITY FLOOR ===
    activity_penalty = 1.0
    if f["recent3"] < 30: activity_penalty = 0.1
    elif f["recent3"] < 60: activity_penalty = 0.25
    elif f["recent3"] < 120: activity_penalty = 0.5
    elif f["recent3"] < 200: activity_penalty = 0.7
    elif f["recent3"] < 300: activity_penalty = 0.85
    elif f["recent3"] < 400: activity_penalty = 0.95

    # HARSHER penalty for very low retention rate (recent3/visits)
    if f["retention_rate"] < 0.01:  # Less than 1% of total visits in last 3 days
        activity_penalty *= 0.2
    elif f["retention_rate"] < 0.02:
        activity_penalty *= 0.4
    elif f["retention_rate"] < 0.05:
        activity_penalty *= 0.6

    # Reduce penalty for high engagement or strong growth
    if activity_penalty < 1.0:
        if f["engagement_score"] >= 2.0: activity_penalty = 0.5 + activity_penalty * 0.5
        elif f["engagement_score"] >= 1.5: activity_penalty = 0.6 + activity_penalty * 0.4
        elif f["engagement_score"] >= 1.0: activity_penalty = 0.7 + activity_penalty * 0.3
        if not f["is_new"] and not is_slow_burn and f["velocity_trend_reliable"]:
            if f["velocity_trend"] >= 3.0: activity_penalty = 0.5 + activity_penalty * 0.5
            elif f["velocity_trend"] >= 2.0: activity_penalty = 0.6 + activity_penalty * 0.4
            elif f["velocity_trend"] >= 1.5: activity_penalty = 0.7 + activity_penalty * 0.3
            elif f["velocity_trend"] >= 1.2: activity_penalty = 0.8 + activity_penalty * 0.2
    score *= activity_penalty

    # === DECELERATION PENALTY ===
    if f["accel3"] < -300: score *= 0.2
    elif f["accel3"] < -100: score *= 0.5
    elif f["accel3"] < -30: score *= 0.75

    # === STALE GAME PENALTY ===
    if not f["is_new"] and not is_late_bloomer and not is_near_cap_steady:
        # Stricter stale threshold: vt < 1.15 (was 1.05)
        if f["days"] > 120 and f["velocity_trend"] < 1.15: score *= 0.3
        elif f["days"] > 60 and f["velocity_trend"] < 1.05: score *= 0.5
        if f["days"] > 180: score *= 0.4

    # === NEAR-CAP PENALTY WITHOUT GROWTH ===
    # SOFTER: only apply if velocity_trend is reliably low, and not for late bloomers
    if f["visits"] > 20000 and f["velocity_trend_reliable"] and f["velocity_trend"] < 1.03 and not is_late_bloomer and not is_near_cap_steady:
        score *= 0.5  # Less harsh (was 0.35)

    # === GROWTH TRAJECTORY FOR ESTABLISHED GAMES ===
    growth_mult = 1.0
    if not f["is_new"] and f["velocity_trend_reliable"]:
        vt = f["velocity_trend"]

        # Handle special patterns FIRST
        if is_slow_burn:
            growth_mult *= 1.3
        elif is_near_cap_steady:
            growth_mult *= 1.5  # Strong boost for near-cap steady growth
        elif is_late_bloomer:
            growth_mult *= 1.5
        elif vt >= 5.0:
            # EXTREME velocity - likely spike/anomaly, penalize
            growth_mult *= 0.5
        elif vt >= 3.0:
            growth_mult *= 1.8
        elif vt >= 2.5:
            growth_mult *= 1.5
        elif vt >= 2.0:
            growth_mult *= 1.3
        elif vt >= 1.5:
            growth_mult *= 1.0
        elif vt >= 1.2:
            growth_mult *= 1.0
        elif vt >= 1.05:
            growth_mult *= 1.0  # Slow steady growth - no penalty
        elif vt < 1.0:
            growth_mult *= 0.3

        # Acceleration bonus (not double-counted with slope)
        if f["accel3"] > 300: growth_mult *= 1.25
        elif f["accel3"] > 100: growth_mult *= 1.15
        elif f["accel3"] > 30: growth_mult *= 1.05

        # Extra boost for near-cap games with strong sustained growth
        if f["visits"] > 20000 and not is_late_bloomer and not is_near_cap_steady:
            if f["velocity_trend"] >= 1.5 and f["growth_slope_reliable"] and f["growth_slope"] > 30:
                growth_mult *= 1.5
            elif f["velocity_trend"] >= 1.3 and f["accel3"] > 100:
                growth_mult *= 1.3
            elif f["velocity_trend"] >= 1.2 and f["accel3"] > 50:
                growth_mult *= 1.15
            elif f["velocity_trend"] >= 1.1 and f["accel3"] > 20:
                growth_mult *= 1.1

    # === GROWTH TRAJECTORY FOR NEW GAMES WITH ENOUGH DATA (prd >= 7) ===
    if f["is_new"] and f["post_release_days"] >= 7 and f["velocity_trend_reliable"]:
        vt = f["velocity_trend"]
        if vt >= 5.0:
            growth_mult *= 0.5  # Extreme velocity penalty
        elif vt >= 2.0: growth_mult *= 1.3
        elif vt >= 1.5: growth_mult *= 1.1
        elif vt >= 1.2: growth_mult *= 1.0
        elif vt >= 1.05: growth_mult *= 1.0
        elif vt < 1.0: growth_mult *= 0.6

        if f["accel3"] > 500: growth_mult *= 1.3
        elif f["accel3"] > 200: growth_mult *= 1.2
        elif f["accel3"] > 50: growth_mult *= 1.1
        elif f["accel3"] > 20: growth_mult *= 1.05

    # === SPECIAL BOOST: LOW BASE BUT STRONG GROWTH ===
    if (not f["is_new"] or f["post_release_days"] >= 7) and f["velocity_trend_reliable"]:
        if f["recent3"] < 300 and f["velocity_trend"] >= 2.5 and f["engagement_score"] >= 1.5:
            growth_mult *= 1.6
        elif f["recent3"] < 500 and f["velocity_trend"] >= 3.0 and f["engagement_score"] >= 1.2:
            growth_mult *= 1.4

    # === ENGAGEMENT SIGNAL (for games with reliable velocity) ===
    engagement_mult = 1.0
    if f["is_new"] and f["post_release_days"] >= 7:
        # REDUCED engagement boost for new games with reliable velocity
        if f["engagement_score"] >= 2.0: engagement_mult *= 1.2
        elif f["engagement_score"] >= 1.5: engagement_mult *= 1.1
        elif f["engagement_score"] >= 1.0: engagement_mult *= 1.05
        elif f["engagement_score"] >= 0.5: engagement_mult *= 1.02
        if f["session"] > 20 and f["fav_ratio"] > 0.05:
            engagement_mult *= 1.05
    elif not f["is_new"]:
        vt = f["velocity_trend"]
        if vt > 1.2 and f["engagement_score"] < 0.7:
            # Penalty for high growth with very low engagement
            engagement_mult *= 0.3
        elif vt > 1.1:
            # REDUCED engagement boost for established games
            if f["engagement_score"] >= 2.0: engagement_mult *= 1.1
            elif f["engagement_score"] >= 1.5: engagement_mult *= 1.05
            elif f["engagement_score"] >= 1.0: engagement_mult *= 1.03
            elif f["engagement_score"] >= 0.5: engagement_mult *= 1.01
            elif f["engagement_score"] < 0.5:
                engagement_mult *= 0.7
        elif vt < 1.05 and f["engagement_score"] >= 1.5:
            engagement_mult *= 0.9

    # === NEW GAME SPECIFIC PATTERNS (post_release_days >= 7 only) ===
    new_game_mult = 1.0
    if f["is_new"] and f["post_release_days"] >= 7 and f["velocity_trend_reliable"]:
        cv = f["cv3"]
        if f["recent3"] > 500 and cv < 0.25 and f["velocity_trend"] > 1.1 and f["engagement_score"] >= 1.2:
            new_game_mult *= 1.2
        elif f["recent3"] > 300 and cv < 0.35 and f["velocity_trend"] > 1.05 and f["engagement_score"] >= 1.0:
            new_game_mult *= 1.1
        elif f["recent3"] > 150 and cv < 0.5 and f["velocity_trend"] > 1.0:
            new_game_mult *= 1.05

    # === RECENCY BONUS ===
    recency_mult = 1.0
    if f["days"] <= 5: recency_mult *= 1.15
    elif f["days"] <= 10: recency_mult *= 1.1
    elif f["days"] <= 21: recency_mult *= 1.03

    # === SLOPE SIGNAL ===
    slope_mult = 1.0
    if f["is_new"] and f["post_release_days"] >= 7 and f["growth_slope_reliable"]:
        if f["growth_slope"] > 200: slope_mult *= 1.8
        elif f["growth_slope"] > 100: slope_mult *= 1.5
        elif f["growth_slope"] > 50: slope_mult *= 1.3
        elif f["growth_slope"] > 20: slope_mult *= 1.15
        elif f["growth_slope"] > 5: slope_mult *= 1.05
        elif f["growth_slope"] > -5: slope_mult *= 0.5  # Flat slope = no growth within window
        elif f["growth_slope"] < -50:
            if has_strong_retention: slope_mult *= 0.8
            else: slope_mult *= 0.4
        elif f["growth_slope"] < -20:
            if has_strong_retention: slope_mult *= 0.9
            else: slope_mult *= 0.7
    elif f["is_new"] and f["post_release_days"] < 7:
        # Very few post-release days: slope unreliable, but APPLY PENALTY for negative slope
        # unless strong retention
        if f["growth_slope"] < -100:
            if has_strong_retention or is_day1_launch: slope_mult *= 0.9
            else: slope_mult *= 0.5
        elif f["growth_slope"] < -50:
            if has_strong_retention or is_day1_launch: slope_mult *= 0.95
            else: slope_mult *= 0.7
        elif f["growth_slope"] < -20:
            if has_strong_retention or is_day1_launch: slope_mult *= 1.0
            else: slope_mult *= 0.85
        elif f["growth_slope"] > 50 and has_strong_retention:
            slope_mult *= 1.15  # Strong positive slope + retention = good
        else:
            slope_mult = 1.0
    elif not f["is_new"] and f["growth_slope_reliable"]:
        if f["growth_slope"] > 100: slope_mult *= 1.3
        elif f["growth_slope"] > 50: slope_mult *= 1.15
        elif f["growth_slope"] > 20: slope_mult *= 1.05
        elif f["growth_slope"] < -50: slope_mult *= 0.7

    # === RETENTION BONUS (especially for new games) ===
    retention_mult = 1.0
    if f["is_new"]:
        if f["retention_rate"] >= 0.3: retention_mult *= 1.5  # Very high retention (day-1 launch)
        elif f["retention_rate"] >= 0.2: retention_mult *= 1.3
        elif f["retention_rate"] >= 0.1: retention_mult *= 1.1
        elif f["retention_rate"] >= 0.05: retention_mult *= 1.05
    elif is_near_cap_steady:
        # Near-cap steady growers often have lower retention but consistent growth
        retention_mult *= 1.1

    # === WEEK-TYPE ADJUSTMENTS ===
    week_mult = 1.0
    if week_type == "viral":
        if f["recent3"] > 150: week_mult *= 1.2
        if not f["is_new"] and f["velocity_trend_reliable"] and f["velocity_trend"] > 1.0: week_mult *= 1.1
        if f["is_new"] and f["post_release_days"] >= 7: week_mult *= 1.15
        if f["velocity_trend_reliable"]:
            if f["velocity_trend"] >= 3.0: week_mult *= 1.3
            elif f["velocity_trend"] >= 2.0: week_mult *= 1.2
            elif f["velocity_trend"] >= 1.5: week_mult *= 1.1
        if f["growth_slope_reliable"] and f["growth_slope"] > 50: week_mult *= 1.15
        elif f["growth_slope_reliable"] and f["growth_slope"] > 20: week_mult *= 1.07
        if f["accel3"] > 200: week_mult *= 1.1
        if f["engagement_score"] >= 2.0: week_mult *= 1.1
        elif f["engagement_score"] >= 1.5: week_mult *= 1.05

    elif week_type == "normal":
        # REDUCED boost for established games with high vt
        if not f["is_new"] and f["velocity_trend_reliable"] and f["velocity_trend"] >= 2.0: week_mult *= 1.15
        elif not f["is_new"] and f["velocity_trend_reliable"] and f["velocity_trend"] >= 1.8: week_mult *= 1.05
        if f["growth_slope_reliable"] and f["growth_slope"] > 30: week_mult *= 1.1
        # Boost strong growers with low base
        if not f["is_new"] and f["velocity_trend_reliable"] and f["recent3"] < 500 and f["velocity_trend"] >= 2.5 and f["engagement_score"] >= 1.2:
            week_mult *= 1.25
        # Boost slow burn games
        if is_slow_burn: week_mult *= 1.2
        # Boost near-cap steady growers
        if is_near_cap_steady: week_mult *= 1.3
        # Boost late bloomers
        if is_late_bloomer: week_mult *= 1.5
        # Boost new games with strong retention
        if f["is_new"] and f["post_release_days"] < 7 and has_strong_retention and f["recent3"] > 500:
            week_mult *= 1.3
        if f["is_new"] and f["post_release_days"] >= 7 and f["velocity_trend_reliable"] and f["velocity_trend"] >= 1.5 and f["engagement_score"] >= 2.0:
            week_mult *= 1.1
        # Boost day-1 launches
        if is_day1_launch: week_mult *= 1.4

    elif week_type == "quiet":
        if f["recent3"] < 400: week_mult *= 0.5
        if f["recent3"] < 300: week_mult *= 0.25
        if f["recent3"] < 200: week_mult *= 0.1
        if not f["is_new"] and f["velocity_trend_reliable"]:
            if f["velocity_trend"] < 1.5:
                week_mult *= 0.3
            elif f["velocity_trend"] < 2.0:
                if f["engagement_score"] >= 1.5:
                    week_mult *= 0.85
                elif f["engagement_score"] >= 1.0:
                    week_mult *= 0.65
                else:
                    week_mult *= 0.5
        if f["is_new"] and f["post_release_days"] >= 7 and f["velocity_trend_reliable"] and f["velocity_trend"] < 1.2:
            week_mult *= 0.5
        if f["is_new"] and f["velocity_trend"] < 1.0 and f["engagement_score"] < 1.5:
            week_mult *= 0.5
        if f["growth_slope_reliable"] and f["growth_slope"] > 50 and f["engagement_score"] >= 1.0:
            week_mult *= 1.3
        if f["engagement_score"] >= 1.5: week_mult *= 1.3
        elif f["engagement_score"] >= 1.0: week_mult *= 1.15
        if f["is_new"]:
            if f["recent3"] < 500: week_mult *= 0.5
            if f["engagement_score"] < 1.2: week_mult *= 0.5

    elif week_type == "nothing":
        week_mult *= 0.01

    # COMBINE ALL MULTIPLIERS
    score *= growth_mult * engagement_mult * new_game_mult * recency_mult * slope_mult * retention_mult * week_mult

    # Penalty for new games with prd<7 and very high recent3 but moderate engagement (likely spike)
    if f["is_new"] and f["post_release_days"] < 7 and f["recent3"] > 1500 and f["engagement_score"] < 2.0:
        score *= 0.5

    return max(0.0, score)


def main():
    # Read input from stdin (or file if provided as arg)
    if len(sys.argv) > 1:
        with open(sys.argv[1], "r") as f:
            input_text = f.read()
    else:
        input_text = sys.stdin.read()

    input_text = input_text.strip()
    if not input_text:
        print(json.dumps({"ranked": []}))
        return

    snapshot = json.loads(input_text)
    games = snapshot["games"]

    # Detect week type
    week_type = detect_week_type(games)

    # Filter eligible games (visits < 25000)
    eligible = [g for g in games if g["visits"] < 25000]

    # Score each eligible game
    scored = []
    for g in eligible:
        s = score_game(g, week_type)
        scored.append({"id": g["id"], "score": s})

    # Sort by score descending
    scored.sort(key=lambda x: x["score"], reverse=True)

    # Determine pick count and threshold by week type
    if week_type == "nothing":
        max_picks = 0
        threshold = float("inf")
    elif week_type == "quiet":
        max_picks = 4
        threshold = 100
    elif week_type == "normal":
        max_picks = 6
        threshold = 100
    else:  # viral
        max_picks = 10
        threshold = 50

    # Filter by threshold and take top N
    filtered = [s for s in scored if s["score"] >= threshold]

    # Fallback: if no games pass threshold but we have eligible games, take top scored ones
    if not filtered and scored:
        if week_type != "nothing":
            filtered = scored[:max_picks]
        else:
            filtered = []

    picks = [s["id"] for s in filtered[:max_picks]]

    # Output JSON
    print(json.dumps({"ranked": picks}))


if __name__ == "__main__":
    main()
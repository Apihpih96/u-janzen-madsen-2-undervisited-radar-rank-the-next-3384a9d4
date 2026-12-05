// Undervisited Radar: Rank the Next Roblox Breakout
// Reads a snapshot from stdin, writes ranked game IDs to stdout

interface Game {
  id: string;
  name: string;
  creator: string;
  visits: number;
  favorites: number;
  avg_session_min: number;
  days_since_release: number;
  daily_visits: number[];
}

interface Snapshot {
  snapshot_date: string;
  games: Game[];
}

interface Features {
  recent3: number;
  recent7: number;
  early7: number;
  spikeRatio: number;
  spikePenalty: number;
  cv7: number;
  cv3: number;
  velocityTrend: number;
  growthSlope: number;
  growthSlopeReliable: boolean;
  growthConsistency: number;
  accel3: number;
  favRatio: number;
  session: number;
  days: number;
  visits: number;
  isNew: boolean;
  postReleaseDays: number;
  isLaunchPhase: boolean;
  engagementScore: number;
  maxDaily: number;
}

function computeFeatures(game: Game): Features {
  const d = game.daily_visits;
  const recent3 = d.slice(-3).reduce((a, b) => a + b, 0) / 3;
  const recent7 = d.slice(-7).reduce((a, b) => a + b, 0) / 7;
  const early7 = d.slice(0, 7).reduce((a, b) => a + b, 0) / 7;
  const maxDaily = Math.max(...d);

  let firstNonZeroIdx = -1;
  for (let i = 0; i < d.length; i++) {
    if (d[i] > 0) { firstNonZeroIdx = i; break; }
  }
  const daysSinceRelease = game.days_since_release;
  const isNew = daysSinceRelease < 14;
  const postReleaseDays = firstNonZeroIdx >= 0 ? d.length - firstNonZeroIdx : 0;
  const isLaunchPhase = postReleaseDays < 7 && isNew;

  // Spike detection: compare last 2 days to previous period
  const last2 = (d[12] + d[13]) / 2;
  let spikeRatio = 1;
  if (isNew && firstNonZeroIdx >= 0) {
    const postRelease = d.slice(firstNonZeroIdx);
    if (postRelease.length >= 7) {
      const prev5 = postRelease.slice(-7, -2).reduce((a, b) => a + b, 0) / 5;
      spikeRatio = prev5 > 0 ? last2 / prev5 : (last2 > 0 ? 10 : 1);
    } else {
      const prev3 = d.slice(-5, -2).reduce((a, b) => a + b, 0) / 3;
      spikeRatio = prev3 > 0 ? last2 / prev3 : (last2 > 0 ? 5 : 1);
    }
  } else {
    const prev5 = d.slice(7, 12).reduce((a, b) => a + b, 0) / 5;
    spikeRatio = prev5 > 0 ? last2 / prev5 : (last2 > 0 ? 10 : 1);
  }

  // Spike penalty - NO penalty during launch phase (first 7 post-release days)
  // Launch growth is expected, not a suspicious spike
  let spikePenalty = 1;
  if (isLaunchPhase) {
    spikePenalty = 1.0;
  } else {
    if (spikeRatio > 10) spikePenalty = 0.1;
    else if (spikeRatio > 5) spikePenalty = 0.2;
    else if (spikeRatio > 3) spikePenalty = 0.4;
    else if (spikeRatio > 2) spikePenalty = 0.7;
  }

  // Consistency (coefficient of variation)
  let cv7 = 0;
  if (isNew && firstNonZeroIdx >= 0) {
    const postRelease = d.slice(firstNonZeroIdx);
    const last7post = postRelease.slice(-7);
    const mean7 = last7post.reduce((a, b) => a + b, 0) / last7post.length;
    const std7 = Math.sqrt(last7post.reduce((s, x) => s + (x - mean7) ** 2, 0) / last7post.length);
    cv7 = mean7 > 0 ? std7 / mean7 : 0;
  } else {
    const last7 = d.slice(-7);
    const mean7 = last7.reduce((a, b) => a + b, 0) / 7;
    const std7 = Math.sqrt(last7.reduce((s, x) => s + (x - mean7) ** 2, 0) / 7);
    cv7 = mean7 > 0 ? std7 / mean7 : 0;
  }

  const last3 = d.slice(-3);
  const mean3 = last3.reduce((a, b) => a + b, 0) / 3;
  const std3 = Math.sqrt(last3.reduce((s, x) => s + (x - mean3) ** 2, 0) / 3);
  const cv3 = mean3 > 0 ? std3 / mean3 : 0;

  // Growth: velocity trend
  let velocityTrend = 1;
  if (isNew && firstNonZeroIdx >= 0) {
    const postRelease = d.slice(firstNonZeroIdx);
    const mid = Math.floor(postRelease.length / 2);
    const firstHalf = postRelease.slice(0, mid);
    const secondHalf = postRelease.slice(mid);
    const firstAvg = firstHalf.reduce((a, b) => a + b, 0) / firstHalf.length;
    const secondAvg = secondHalf.reduce((a, b) => a + b, 0) / secondHalf.length;
    velocityTrend = firstAvg > 0 ? secondAvg / firstAvg : (secondAvg > 0 ? 10 : 1);
  } else {
    velocityTrend = early7 > 0 ? recent7 / early7 : (recent7 > 0 ? 10 : 1);
  }

  // Linear growth slope - reliable only with >=7 post-release days
  let growthSlope = 0;
  let growthSlopeReliable = false;
  let growthConsistency = 0;
  if (firstNonZeroIdx >= 0) {
    const post = d.slice(firstNonZeroIdx);
    const n = post.length;
    growthSlopeReliable = n >= 7;
    if (n >= 2) {
      const x = [...Array(n).keys()];
      const y = post;
      const sumX = x.reduce((a, b) => a + b, 0);
      const sumY = y.reduce((a, b) => a + b, 0);
      const sumXY = x.reduce((s, xi, i) => s + xi * y[i], 0);
      const sumXX = x.reduce((s, xi) => s + xi * xi, 0);
      const denom = n * sumXX - sumX * sumX;
      growthSlope = denom !== 0 ? (n * sumXY - sumX * sumY) / denom : 0;

      // R-squared for growth consistency
      const yMean = sumY / n;
      const ssTot = y.reduce((s, yi) => s + (yi - yMean) ** 2, 0);
      const ssRes = y.reduce((s, yi, i) => {
        const pred = growthSlope * x[i] + (sumY - growthSlope * sumX) / n;
        return s + (yi - pred) ** 2;
      }, 0);
      growthConsistency = ssTot > 0 ? 1 - ssRes / ssTot : 0;
    }
  }

  const prev3 = d.slice(-6, -3).reduce((a, b) => a + b, 0) / 3;
  const accel3 = recent3 - prev3;

  const favRatio = game.visits > 0 ? game.favorites / game.visits : 0;
  const session = game.avg_session_min;
  const days = game.days_since_release;
  const visits = game.visits;

  // Engagement score: favRatio (0.05=0.5, 0.1=1.0, 0.15=1.5) + session (10=0.5, 20=1.0, 30=1.5)
  const engagementScore = Math.min(favRatio * 10, 2) + Math.min(session / 20, 1.5);

  return {
    recent3,
    recent7,
    early7,
    spikeRatio,
    spikePenalty,
    cv7,
    cv3,
    velocityTrend,
    growthSlope,
    growthSlopeReliable,
    growthConsistency,
    accel3,
    favRatio,
    session,
    days,
    visits,
    isNew,
    postReleaseDays,
    isLaunchPhase,
    engagementScore,
    maxDaily,
  };
}

type WeekType = 'nothing' | 'quiet' | 'normal' | 'viral';

function detectWeekType(games: Game[]): WeekType {
  const established = games.filter(g => g.visits >= 25000);
  if (established.length === 0) return 'normal';

  const dailyPlatform = new Array(14).fill(0);
  established.forEach(g => {
    g.daily_visits.forEach((v, i) => dailyPlatform[i] += v);
  });

  const earlyAvg = dailyPlatform.slice(0, 3).reduce((a, b) => a + b, 0) / 3;
  const recentAvg = dailyPlatform.slice(-3).reduce((a, b) => a + b, 0) / 3;
  const trend = earlyAvg > 0 ? recentAvg / earlyAvg : 1;

  if (trend < 0.92) return 'nothing';
  if (trend < 1.02) return 'quiet';
  if (trend < 1.20) return 'normal';
  return 'viral';
}

function scoreGame(game: Game, weekType: WeekType): number {
  const f = computeFeatures(game);
  const cv = f.isNew ? f.cv3 : f.cv7;
  const isVeryNew = f.days <= 3;
  const isLaunch = f.isLaunchPhase;

  // === BASELINE: small constant + minor velocity component ===
  let score = 80 + Math.min(f.recent7, 300) * 0.25;

  // === HARD FILTERS ===
  score *= f.spikePenalty;

  // CV penalty - much lighter for very new games (they naturally have high variance)
  if (isVeryNew) {
    // Very new games: almost no CV penalty, they have few data points
    if (cv > 2.0) score *= 0.7;
    else if (cv > 1.5) score *= 0.85;
    else if (cv > 1.0) score *= 0.95;
  } else if (f.isNew) {
    // New games (4-13 days): moderate CV penalty
    if (cv > 1.0) score *= 0.5;
    else if (cv > 0.7) score *= 0.7;
    else if (cv > 0.5) score *= 0.85;
    else if (cv < 0.25) score *= 1.1;
  } else {
    // Established games: standard CV penalty
    if (cv > 1.0) score *= 0.3;
    else if (cv > 0.7) score *= 0.5;
    else if (cv > 0.5) score *= 0.7;
    else if (cv < 0.25) score *= 1.1;
  }

  // Recent3 thresholds - must have meaningful recent activity
  // For established games with high velocity trend, be more lenient
  const highVtEstablished = !f.isNew && f.velocityTrend >= 2.5;
  if (f.recent3 < 50) score *= 0.1;
  else if (f.recent3 < 100) score *= 0.2;
  else if (f.recent3 < 200) score *= 0.4;
  else if (f.recent3 < 300) score *= highVtEstablished ? 0.8 : 0.6;
  else if (f.recent3 < 400) score *= highVtEstablished ? 0.9 : 0.8;

  // Acceleration penalties
  if (f.accel3 < -200) score *= 0.3;
  else if (f.accel3 < -50) score *= 0.6;

  // Old established games with no growth
  if (!f.isNew && f.days > 90 && f.velocityTrend < 1.1) score *= 0.4;
  if (!f.isNew && f.days > 150) score *= 0.5;

  // Near 25k ceiling with no growth
  if (f.visits > 22000 && f.velocityTrend < 1.05) score *= 0.4;

  // === GROWTH TRAJECTORY (primary multiplier for established games) ===
  if (!f.isNew) {
    if (f.velocityTrend >= 2.0) score *= 1.5;
    else if (f.velocityTrend >= 1.5) score *= 1.3;
    else if (f.velocityTrend >= 1.2) score *= 1.15;
    else if (f.velocityTrend >= 1.05) score *= 1.05;
    else if (f.velocityTrend < 1.0) score *= 0.5;
  }

  if (f.growthSlopeReliable && f.growthSlope > 0) {
    if (f.growthSlope > 100) score *= 1.4;
    else if (f.growthSlope > 50) score *= 1.25;
    else if (f.growthSlope > 20) score *= 1.15;
    else if (f.growthSlope > 5) score *= 1.05;
  }

  // Growth consistency bonus
  if (f.growthSlopeReliable && f.growthConsistency > 0.7 && f.growthSlope > 0) {
    score *= 1.1;
  }

  if (f.accel3 > 200) score *= 1.15;
  else if (f.accel3 > 50) score *= 1.05;

  // === ENGAGEMENT ===
  if (f.isNew) {
    // New games: engagement is primary signal (cap at 1.5x for very new, 1.4x for older new)
    const cap = f.days <= 7 ? 1.5 : 1.4;
    if (f.engagementScore >= 2.0) score *= cap;
    else if (f.engagementScore >= 1.5) score *= Math.min(1.4, cap);
    else if (f.engagementScore >= 1.0) score *= 1.25;
    else if (f.engagementScore >= 0.5) score *= 1.1;
    // Extra session bonus
    if (f.session > 20 && f.favRatio > 0.04) score *= 1.1;
    if (f.session > 15 && f.favRatio > 0.05) score *= 1.05;
  } else {
    // Established: engagement amplifies growth
    if (f.velocityTrend > 1.05) {
      if (f.engagementScore >= 2.0) score *= 1.3;
      else if (f.engagementScore >= 1.5) score *= 1.2;
      else if (f.engagementScore >= 1.0) score *= 1.1;
      else if (f.engagementScore >= 0.5) score *= 1.05;
    }
  }

  // === NEW GAME SPECIFIC ===
  if (f.isNew) {
    // Strong steady launch: consistent velocity + positive trend + engagement
    // Require higher velocity_trend for the bonus
    if (f.recent3 > 400 && cv < 0.3 && f.velocityTrend > 1.2 && f.engagementScore >= 1.0) score *= 1.3;
    else if (f.recent3 > 200 && cv < 0.4 && f.velocityTrend > 1.15 && f.engagementScore >= 0.8) score *= 1.15;
    else if (f.recent3 > 100 && cv < 0.5 && f.velocityTrend > 1.1) score *= 1.05;

    // Declining early trend but strong engagement + high recent3 = staying power
    // Don't penalize launch-phase games with declining trend if they have high engagement
    if (f.velocityTrend < 1.0 && f.engagementScore >= 1.2) {
      if (isLaunch && f.recent3 > 500) {
        score *= 1.3;  // Boost for launch-phase with high engagement
      } else {
        score *= 1.2;
      }
    }
    // Reduce engagement bonus for new games with flat/declining trend
    // (handled by not adding extra bonus when velocityTrend < 1.15)
  }

  // === RECENCY ===
  if (f.days <= 7) score *= 1.1;
  else if (f.days <= 14) score *= 1.05;
  else if (f.days <= 30) score *= 1.02;

  // === WEEK-TYPE ADJUSTMENTS ===
  switch (weekType) {
    case 'viral':
      // Viral week: reward growth, heavily penalize declining trends
      if (f.recent3 > 100) score *= 1.15;
      if (!f.isNew && f.velocityTrend > 1.0) score *= 1.1;
      if (f.isNew) score *= 1.1;
      if (f.engagementScore >= 1.0) score *= 1.1;
      // Heavy penalty for declining trends in viral week
      if (f.velocityTrend < 1.0) score *= 0.3;
      // Very new games with high velocity trend get extra boost
      if (f.isNew && f.velocityTrend >= 3.0) score *= 1.5;
      // Viral week: boost high velocity trend games aggressively
      if (f.velocityTrend >= 4.0) score *= 1.3;
      else if (f.velocityTrend >= 2.5) score *= 1.2;
      else if (f.velocityTrend >= 1.5) score *= 1.1;
      break;

    case 'normal':
      if (!f.isNew) {
        if (f.velocityTrend >= 3.0) score *= 1.5;
        else if (f.velocityTrend >= 2.5) score *= 1.4;
        else if (f.velocityTrend >= 2.0) score *= 1.25;
        else if (f.velocityTrend >= 1.5) score *= 1.15;
        else if (f.velocityTrend >= 1.3) score *= 1.1;
      }
      if (f.growthSlopeReliable && f.growthSlope > 20) score *= 1.05;
      // Penalize declining trends
      if (f.velocityTrend < 1.0) score *= 0.6;
      // Reduce engagement bonus for established games with low engagement
      else if (f.velocityTrend > 1.05 && f.engagementScore < 0.8) score *= 0.9;
      break;

    case 'quiet':
      // Heavy penalty for low velocity
      if (f.recent3 < 400) score *= 0.5;
      if (f.recent3 < 300) score *= 0.25;
      if (f.recent3 < 200) score *= 0.1;
      // Penalize flat/declining trend heavily in quiet weeks
      if (!f.isNew && f.velocityTrend < 1.2) score *= 0.4;
      // New game declining trend penalty ONLY if engagement not high enough
      if (f.isNew && f.velocityTrend < 1.0 && f.engagementScore < 1.2) score *= 0.5;
      // Strong growth bonus in quiet weeks - ONLY with decent engagement
      if (!f.isNew && f.velocityTrend >= 2.0 && f.engagementScore >= 1.0) score *= 1.5;
      if (f.growthSlopeReliable && f.growthSlope > 50 && f.engagementScore >= 1.0) score *= 1.3;
      // Engagement critical in quiet weeks
      if (f.engagementScore >= 1.5) score *= 1.3;
      else if (f.engagementScore >= 1.0) score *= 1.15;
      // New games need strong signals - but launch-phase games with high recent3 get a pass
      if (f.isNew) {
        if (f.recent3 < 500 && !isLaunch) score *= 0.5;
        if (f.engagementScore < 1.0 && !isLaunch) score *= 0.5;
      }
      break;
  }

  return Math.max(0, score);
}

function main() {
  const input = require('fs').readFileSync(0, 'utf-8').trim();
  if (!input) {
    console.log(JSON.stringify({ ranked: [] }));
    return;
  }

  const snapshot: Snapshot = JSON.parse(input);
  const weekType = detectWeekType(snapshot.games);

  const eligible = snapshot.games.filter(g => g.visits < 25000);

  const scored = eligible.map(g => ({
    id: g.id,
    score: scoreGame(g, weekType),
  }));

  scored.sort((a, b) => b.score - a.score);

  let maxPicks = 10;
  let threshold = 150;

  switch (weekType) {
    case 'nothing':
      maxPicks = 0;
      threshold = Infinity;
      break;
    case 'quiet':
      maxPicks = 4;
      threshold = 250;
      break;
    case 'normal':
      maxPicks = 8;
      threshold = 220;
      break;
    case 'viral':
      maxPicks = 10;
      threshold = 100;
      break;
  }

  const filtered = scored.filter(s => s.score >= threshold);
  const picks = filtered.slice(0, maxPicks).map(s => s.id);

  console.log(JSON.stringify({ ranked: picks }));
}

main();
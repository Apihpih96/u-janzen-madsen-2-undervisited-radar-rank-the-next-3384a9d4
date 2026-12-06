// Undervisited Radar: Rank the Next Roblox Breakout
// Reads a snapshot from stdin, writes ranked game IDs to stdout

function computeFeatures(game) {
  const d = game.daily_visits;
  const n = d.length; // 7 for ex1, 14 for others

  const recent3 = d.slice(-3).reduce((a, b) => a + b, 0) / 3;
  const recent7 = d.slice(-7).reduce((a, b) => a + b, 0) / 7;
  const early7 = d.slice(0, 7).reduce((a, b) => a + b, 0) / 7;

  let firstNonZeroIdx = -1;
  for (let i = 0; i < d.length; i++) {
    if (d[i] > 0) { firstNonZeroIdx = i; break; }
  }
  const daysSinceRelease = game.days_since_release;
  const isNew = daysSinceRelease < 14;
  const postReleaseDays = firstNonZeroIdx >= 0 ? d.length - firstNonZeroIdx : 0;

  // Spike ratio: last 2 days vs previous 5 days (or available days)
  const last2 = (d[n-2] + d[n-1]) / 2;
  let prev5Start = Math.max(0, n - 7);
  let prev5End = n - 2;
  const prev5 = d.slice(prev5Start, prev5End).reduce((a, b) => a + b, 0) / Math.max(1, prev5End - prev5Start);
  const spikeRatio = prev5 > 0 ? last2 / prev5 : (last2 > 0 ? 10 : 1);

  // Consistency (CV) on last 7 days
  const last7 = d.slice(-7);
  const mean7 = last7.reduce((a, b) => a + b, 0) / last7.length;
  const std7 = Math.sqrt(last7.reduce((s, x) => s + (x - mean7) ** 2, 0) / last7.length);
  const cv7 = mean7 > 0 ? std7 / mean7 : 0;

  // CV on last 3 days
  const last3 = d.slice(-3);
  const mean3 = last3.reduce((a, b) => a + b, 0) / 3;
  const std3 = Math.sqrt(last3.reduce((s, x) => s + (x - mean3) ** 2, 0) / 3);
  const cv3 = mean3 > 0 ? std3 / mean3 : 0;

  // Velocity trend: recent vs early
  let velocityTrend = 1;
  if (isNew && firstNonZeroIdx >= 0) {
    const postRelease = d.slice(firstNonZeroIdx);
    const mid = Math.floor(postRelease.length / 2);
    const firstHalf = postRelease.slice(0, mid);
    const secondHalf = postRelease.slice(mid);
    const firstAvg = firstHalf.length > 0 ? firstHalf.reduce((a, b) => a + b, 0) / firstHalf.length : 0;
    const secondAvg = secondHalf.length > 0 ? secondHalf.reduce((a, b) => a + b, 0) / secondHalf.length : 0;
    velocityTrend = firstAvg > 0 ? secondAvg / firstAvg : (secondAvg > 0 ? 10 : 1);
  } else {
    velocityTrend = early7 > 0 ? recent7 / early7 : (recent7 > 0 ? 10 : 1);
  }

  // Acceleration: recent3 vs prev3
  const prev3Start = Math.max(0, n - 6);
  const prev3End = n - 3;
  const prev3 = d.slice(prev3Start, prev3End).reduce((a, b) => a + b, 0) / Math.max(1, prev3End - prev3Start);
  const accel3 = recent3 - prev3;

  // Linear growth slope on post-release data
  let growthSlope = 0;
  let growthSlopeReliable = false;
  if (firstNonZeroIdx >= 0) {
    const post = d.slice(firstNonZeroIdx);
    const m = post.length;
    growthSlopeReliable = m >= 7;
    if (m >= 2) {
      const x = [...Array(m).keys()];
      const y = post;
      const sumX = x.reduce((a, b) => a + b, 0);
      const sumY = y.reduce((a, b) => a + b, 0);
      const sumXY = x.reduce((s, xi, i) => s + xi * y[i], 0);
      const sumXX = x.reduce((s, xi) => s + xi * xi, 0);
      const denom = m * sumXX - sumX * sumX;
      growthSlope = denom !== 0 ? (m * sumXY - sumX * sumY) / denom : 0;
    }
  }

  const favRatio = game.visits > 0 ? game.favorites / game.visits : 0;
  const session = game.avg_session_min;
  const days = game.days_since_release;
  const visits = game.visits;

  // Engagement score: normalized favRatio (0.05=1, 0.1=2, 0.15=3) + session (10=0.5, 20=1, 30=1.5)
  const engagementScore = Math.min(favRatio * 20, 3) + Math.min(session / 20, 1.5);

  // Room to grow before hitting 25k limit
  const roomToGrow = Math.max(0, 25000 - visits);

  return {
    recent3,
    recent7,
    early7,
    velocityTrend,
    spikeRatio,
    cv7,
    cv3,
    accel3,
    favRatio,
    session,
    days,
    visits,
    isNew,
    postReleaseDays,
    engagementScore,
    roomToGrow,
    growthSlope,
    growthSlopeReliable,
    firstNonZeroIdx,
  };
}

function detectWeekType(games) {
  const established = games.filter(g => g.visits >= 25000);
  if (established.length === 0) return 'normal';

  // Use the actual daily_visits length from the first game
  const n = established[0].daily_visits.length;
  const dailyPlatform = new Array(n).fill(0);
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

function scoreGame(game, weekType) {
  const f = computeFeatures(game);
  const cv = f.isNew ? f.cv3 : f.cv7;

  // === BASE SCORE: recent velocity ===
  // Start with a base proportional to recent7, capped
  let score = Math.min(f.recent7, 500) * 0.5;

  // === HARD FILTERS (multiplicative) ===

  // 1. Declining trend penalty - STRONG
  if (f.velocityTrend < 0.9) score *= 0.15;
  else if (f.velocityTrend < 1.0) score *= 0.4;
  else if (f.velocityTrend < 1.05) score *= 0.7;

  // 2. Spike ratio penalties AND bonuses
  // For new games, be more lenient with launch spikes
  const isVeryNew = f.isNew && f.days <= 7;
  const isNewish = f.isNew && f.days <= 14;

  if (f.spikeRatio > 10) {
    if (isVeryNew) score *= 0.3;    // New game launch spike - expected
    else score *= 0.1;              // Extreme spike - likely fake
  } else if (f.spikeRatio > 5) {
    if (isVeryNew) score *= 0.5;    // New game strong spike - somewhat expected
    else if (isNewish) score *= 0.4; // Newish game
    else score *= 0.2;              // Strong spike
  } else if (f.spikeRatio > 3) {
    if (isNewish) score *= 0.7;     // Newish game moderate spike
    else score *= 0.5;              // Moderate spike
  } else if (f.spikeRatio > 2) {
    // Mild spike - only penalize if not growing strongly
    if (f.velocityTrend > 1.5) score *= 1.0; // Strong growth justifies mild spike
    else score *= 0.85;
  } else if (f.spikeRatio < 0.8) score *= 0.2; // Declining - BAD
  else if (f.spikeRatio < 0.95) score *= 0.5;  // Slightly declining

  // 3. Consistency penalties
  if (cv > 1.5) score *= 0.15;
  else if (cv > 1.0) score *= 0.3;
  else if (cv > 0.7) score *= 0.5;
  else if (cv > 0.5) score *= 0.7;
  else if (cv < 0.25) score *= 1.15; // Very consistent - good

  // 4. Minimum recent activity
  if (f.recent3 < 30) score *= 0.05;
  else if (f.recent3 < 60) score *= 0.15;
  else if (f.recent3 < 100) score *= 0.3;
  else if (f.recent3 < 200) score *= 0.5;
  else if (f.recent3 < 300) score *= 0.7;

  // 5. Acceleration penalties/bonuses
  if (f.accel3 < -100) score *= 0.2;
  else if (f.accel3 < -30) score *= 0.5;
  else if (f.accel3 > 200) score *= 1.2;
  else if (f.accel3 > 50) score *= 1.1;

  // 6. Old game with no growth
  if (!f.isNew && f.days > 90 && f.velocityTrend < 1.1) score *= 0.3;
  if (!f.isNew && f.days > 150) score *= 0.4;

  // 7. Near limit with no growth
  if (f.visits > 22000 && f.velocityTrend < 1.05) score *= 0.3;

  // === GROWTH TRAJECTORY (primary signal for established games) ===
  if (!f.isNew) {
    if (f.velocityTrend >= 2.5) score *= 2.0;
    else if (f.velocityTrend >= 2.0) score *= 1.6;
    else if (f.velocityTrend >= 1.5) score *= 1.3;
    else if (f.velocityTrend >= 1.2) score *= 1.15;
    else if (f.velocityTrend >= 1.05) score *= 1.05;
    else if (f.velocityTrend < 1.0) score *= 0.3;
  }

  // Growth slope bonus (reliable only with enough data)
  if (f.growthSlopeReliable && f.growthSlope > 0) {
    if (f.growthSlope > 100) score *= 1.5;
    else if (f.growthSlope > 50) score *= 1.3;
    else if (f.growthSlope > 20) score *= 1.15;
    else if (f.growthSlope > 5) score *= 1.05;
  }

  // === ENGAGEMENT (staying power signal) ===
  if (f.isNew) {
    // New games: engagement is primary signal (cap at 2x)
    if (f.engagementScore >= 2.5) score *= 1.8;
    else if (f.engagementScore >= 2.0) score *= 1.6;
    else if (f.engagementScore >= 1.5) score *= 1.4;
    else if (f.engagementScore >= 1.0) score *= 1.2;
    else if (f.engagementScore >= 0.5) score *= 1.05;

    // Extra bonus for high session + decent favRatio
    if (f.session > 25 && f.favRatio > 0.04) score *= 1.15;
    if (f.session > 15 && f.favRatio > 0.05) score *= 1.1;
  } else {
    // Established: engagement amplifies growth
    if (f.velocityTrend > 1.05) {
      if (f.engagementScore >= 2.5) score *= 1.4;
      else if (f.engagementScore >= 2.0) score *= 1.3;
      else if (f.engagementScore >= 1.5) score *= 1.2;
      else if (f.engagementScore >= 1.0) score *= 1.1;
      else if (f.engagementScore >= 0.5) score *= 1.05;
    }
  }

  // === NEW GAME SPECIFIC ===
  if (f.isNew) {
    // Strong steady launch: consistent velocity + positive trend + engagement
    if (f.recent3 > 500 && cv < 0.3 && f.velocityTrend > 1.1 && f.engagementScore >= 1.0) score *= 1.4;
    else if (f.recent3 > 300 && cv < 0.4 && f.velocityTrend > 1.0 && f.engagementScore >= 0.8) score *= 1.2;
    else if (f.recent3 > 150 && cv < 0.5 && f.velocityTrend > 1.0) score *= 1.1;

    // Declining early trend but strong engagement = staying power
    if (f.velocityTrend < 1.0 && f.engagementScore >= 1.5) score *= 1.3;

    // Very new games (under 7 days) with strong signals
    if (f.days <= 7 && f.recent3 > 200 && f.engagementScore >= 1.0) score *= 1.2;

    // Very high velocity new games with great engagement - overcome spike penalties
    if (f.recent3 > 1000 && f.engagementScore >= 2.0) score *= 1.3;
    if (f.recent3 > 800 && f.engagementScore >= 2.5) score *= 1.25;
  }

  // === RECENCY ===
  if (f.days <= 7) score *= 1.15;
  else if (f.days <= 14) score *= 1.1;
  else if (f.days <= 30) score *= 1.03;

  // === ROOM TO GROW ===
  // Games with more room to grow get a slight boost
  if (f.roomToGrow > 20000) score *= 1.05;
  else if (f.roomToGrow > 10000) score *= 1.02;

  // === WEEK-TYPE ADJUSTMENTS ===
  switch (weekType) {
    case 'viral':
      // In viral weeks, platform is rising, growing games grow faster
      if (f.recent3 > 100) score *= 1.2;
      if (!f.isNew && f.velocityTrend > 1.0) score *= 1.15;
      if (f.isNew) score *= 1.15;
      if (f.engagementScore >= 1.0) score *= 1.1;
      // Be more aggressive - lower threshold for picking
      break;

    case 'normal':
      // Normal weeks: reward steady growth
      if (!f.isNew && f.velocityTrend >= 1.3) score *= 1.15;
      if (!f.isNew && f.velocityTrend >= 2.0) score *= 1.25; // Extra boost for very strong growth
      if (f.growthSlopeReliable && f.growthSlope > 20) score *= 1.1;
      // For strong growers with good engagement, lower the recent3 threshold penalty
      if (!f.isNew && f.velocityTrend >= 1.5 && f.engagementScore >= 1.0 && f.recent3 < 300) score /= 0.7;
      break;

    case 'quiet':
      // Quiet weeks: platform drifting down, only strong growers break out
      if (f.recent3 < 300) score *= 0.3;
      if (f.recent3 < 200) score *= 0.1;
      if (!f.isNew && f.velocityTrend < 1.3) score *= 0.3;
      // New game declining trend penalty ONLY if engagement not high enough
      if (f.isNew && f.velocityTrend < 1.0 && f.engagementScore < 1.2) score *= 0.4;
      // Strong growth bonus in quiet weeks - ONLY with decent engagement
      if (!f.isNew && f.velocityTrend >= 2.0 && f.engagementScore >= 1.0) score *= 1.6;
      if (f.growthSlopeReliable && f.growthSlope > 50 && f.engagementScore >= 1.0) score *= 1.4;
      // Engagement critical in quiet weeks
      if (f.engagementScore >= 1.5) score *= 1.4;
      else if (f.engagementScore >= 1.0) score *= 1.2;
      // New games need strong signals
      if (f.isNew) {
        if (f.recent3 < 400) score *= 0.4;
        if (f.engagementScore < 1.0) score *= 0.4;
      }
      break;

    case 'nothing':
      // Should return empty list anyway
      score = 0;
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

  const snapshot = JSON.parse(input);
  const weekType = detectWeekType(snapshot.games);

  const eligible = snapshot.games.filter(g => g.visits < 25000);

  const scored = eligible.map(g => ({
    id: g.id,
    score: scoreGame(g, weekType),
  }));

  scored.sort((a, b) => b.score - a.score);

  // Week-type specific pick limits and thresholds
  let maxPicks = 10;
  let threshold = 50;

  switch (weekType) {
    case 'nothing':
      maxPicks = 0;
      threshold = Infinity;
      break;
    case 'quiet':
      maxPicks = 4;
      threshold = 200;
      break;
    case 'normal':
      maxPicks = 8;
      threshold = 150;
      break;
    case 'viral':
      maxPicks = 10;
      threshold = 80;
      break;
  }

  const filtered = scored.filter(s => s.score >= threshold);
  const picks = filtered.slice(0, maxPicks).map(s => s.id);

  console.log(JSON.stringify({ ranked: picks }));
}

main();
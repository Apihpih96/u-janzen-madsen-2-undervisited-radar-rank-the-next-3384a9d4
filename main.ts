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
  velocityTrend: number;
  accel3: number;
  cv7: number;
  cv3: number;
  spikeRatio: number;
  isSpike: boolean;
  isLaunch: boolean;
  growthSlope: number;
  growthSlopeReliable: boolean;
  favRatio: number;
  session: number;
  engagementScore: number;
  days: number;
  visits: number;
  isNew: boolean;
  postReleaseDays: number;
  firstNonZeroIdx: number;
}

function computeFeatures(game: Game): Features {
  const d = game.daily_visits;
  const n = d.length;

  const recent3 = d.slice(-3).reduce((a, b) => a + b, 0) / 3;
  const recent7 = d.slice(-7).reduce((a, b) => a + b, 0) / 7;
  const early7 = d.slice(0, 7).reduce((a, b) => a + b, 0) / 7;

  let firstNonZeroIdx = -1;
  for (let i = 0; i < n; i++) {
    if (d[i] > 0) { firstNonZeroIdx = i; break; }
  }

  const daysSinceRelease = game.days_since_release;
  const isNew = daysSinceRelease <= 14;
  const postReleaseDays = firstNonZeroIdx >= 0 ? n - firstNonZeroIdx : 0;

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

  const prev3 = n >= 6 ? d.slice(-6, -3).reduce((a, b) => a + b, 0) / 3 : recent3;
  const accel3 = recent3 - prev3;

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

  let spikeRatio = 1;
  let isLaunch = false;
  const last2 = (d[n-2] + d[n-1]) / 2;
  if (isNew && firstNonZeroIdx >= 0) {
    const postRelease = d.slice(firstNonZeroIdx);
    if (postRelease.length >= 7) {
      const prev5 = postRelease.slice(-7, -2).reduce((a, b) => a + b, 0) / 5;
      spikeRatio = prev5 > 0 ? last2 / prev5 : (last2 > 0 ? 10 : 1);
      if (firstNonZeroIdx >= n - 7) isLaunch = true;
    } else {
      const prev3 = d.slice(-5, -2).reduce((a, b) => a + b, 0) / 3;
      spikeRatio = prev3 > 0 ? last2 / prev3 : (last2 > 0 ? 5 : 1);
      if (firstNonZeroIdx >= n - 5) isLaunch = true;
    }
  } else {
    const prev5 = n >= 12 ? d.slice(7, 12).reduce((a, b) => a + b, 0) / 5 : d.slice(0, 5).reduce((a, b) => a + b, 0) / 5;
    spikeRatio = prev5 > 0 ? last2 / prev5 : (last2 > 0 ? 10 : 1);
  }
  const isSpike = spikeRatio > 3 && !isLaunch;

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
  const engagementScore = Math.min(favRatio * 15, 2) + Math.min(session / 15, 1.5);

  return {
    recent3,
    recent7,
    early7,
    velocityTrend,
    accel3,
    cv7,
    cv3,
    spikeRatio,
    isSpike,
    isLaunch,
    growthSlope,
    growthSlopeReliable,
    favRatio,
    session,
    engagementScore,
    days: daysSinceRelease,
    visits: game.visits,
    isNew,
    postReleaseDays,
    firstNonZeroIdx,
  };
}

function detectWeekType(games: Game[]): 'nothing' | 'quiet' | 'normal' | 'viral' {
  const established = games.filter(g => g.visits >= 25000);
  if (established.length === 0) return 'normal';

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

function scoreGame(game: Game, weekType: string): number {
  const f = computeFeatures(game);
  const cv = f.isNew ? f.cv3 : f.cv7;

  // Hard filter: essentially dead games
  if (f.recent3 < 15) return 0;

  // === BASE SCORE from recent velocity (log scale) ===
  let score = Math.log10(Math.max(f.recent3, 1)) * 100;

  // === SPIKE PENALTY FOR ESTABLISHED GAMES - CRITICAL FIX ===
  // If established game has a massive spike, it's almost certainly noise
  if (!f.isNew && f.isSpike) {
    if (f.spikeRatio > 10) score -= 300;  // Massive spike = likely dead cat bounce
    else if (f.spikeRatio > 5) score -= 200;
    else if (f.spikeRatio > 3) score -= 120;
    // Also nullify velocity/growth bonuses that came from the spike
    // by not applying them below (handled via early return after penalties)
  }

  // === VELOCITY TREND (growth trajectory) ===
  if (!f.isNew) {
    // For established games, only reward velocity if NOT a spike
    if (!f.isSpike) {
      if (f.velocityTrend >= 2.0) score += 150;
      else if (f.velocityTrend >= 1.5) score += 100;
      else if (f.velocityTrend >= 1.2) score += 60;
      else if (f.velocityTrend >= 1.05) score += 30;
      else if (f.velocityTrend >= 1.0) score += 10;
      else score -= 50; // declining
    } else {
      // Spiky established game - velocity trend is fake, penalize
      score -= 80;
    }
  } else {
    // New games: velocityTrend less reliable, use recent3 + consistency
    if (f.recent3 > 1000 && cv < 0.3) score += 120;
    else if (f.recent3 > 500 && cv < 0.4) score += 80;
    else if (f.recent3 > 200 && cv < 0.5) score += 40;
    else if (f.recent3 > 100) score += 20;
  }

  // === ENGAGEMENT (staying power) - PRIMARY SIGNAL ===
  if (f.engagementScore >= 2.5) score += 130;
  else if (f.engagementScore >= 2.0) score += 100;
  else if (f.engagementScore >= 1.5) score += 70;
  else if (f.engagementScore >= 1.0) score += 40;
  else if (f.engagementScore >= 0.5) score += 15;

  // Extra boost for high session + favRatio combo
  if (f.session > 20 && f.favRatio > 0.08) score += 30;
  else if (f.session > 15 && f.favRatio > 0.05) score += 20;
  else if (f.session > 10 && f.favRatio > 0.03) score += 10;

  // === CONSISTENCY (low CV = reliable growth) ===
  if (cv < 0.2) score += 30;
  else if (cv < 0.3) score += 20;
  else if (cv < 0.5) score += 10;
  else if (cv > 1.0) score -= 60;
  else if (cv > 0.7) score -= 30;
  else if (cv > 0.5) score -= 15;

  // === GROWTH SLOPE (steady daily increase) ===
  if (f.growthSlopeReliable) {
    if (!f.isNew || !f.isSpike) { // Don't reward growth from spikes
      if (f.growthSlope > 100) score += 50;
      else if (f.growthSlope > 50) score += 35;
      else if (f.growthSlope > 20) score += 20;
      else if (f.growthSlope > 5) score += 10;
      else if (f.growthSlope > 0) score += 5;
      else if (f.growthSlope > -20) score -= 15;
      else if (f.growthSlope > -50) score -= 30;
      else score -= 60; // strongly negative - launch spike fading
    }
  } else if (!f.isNew) {
    // For established games without reliable slope, use velocityTrend only (already scored)
  } else {
    // New game with unreliable slope - use accel3 as proxy
    if (f.accel3 > 50) score += 15;
    else if (f.accel3 > 0) score += 5;
    else if (f.accel3 < -50) score -= 20;
    else if (f.accel3 < -100) score -= 40;
  }

  // === SPIKE PENALTY (additional, for non-launch spikes) ===
  if (f.isSpike) {
    if (f.spikeRatio > 10) score -= 100;
    else if (f.spikeRatio > 5) score -= 60;
    else if (f.spikeRatio > 3) score -= 30;
  }

  // === LAUNCH HANDLING: Very new games (1-7 days) with fading but high engagement ===
  if (f.isLaunch) {
    const veryNew = f.postReleaseDays <= 7;
    const highEngagement = f.engagementScore >= 1.5;
    const consistent = cv < 0.4;
    const decentRecent = f.recent3 > 100;

    if (veryNew && highEngagement && consistent && decentRecent) {
      // Fading launch but players stay = strong breakout signal
      // Don't penalize negative growthSlope/accel3, instead reward engagement
      score += 50; // Launch momentum bonus
      // Override growthSlope penalty if it was applied
      if (f.growthSlopeReliable && f.growthSlope < 0) score += 60; // Cancel the negative slope penalty
      else if (!f.growthSlopeReliable && f.accel3 < 0) score += 40; // Cancel accel penalty
    } else if (f.growthSlope > 0 || f.accel3 > 0) {
      // Growing launch
      if (f.engagementScore >= 1.5) score += 40;
      else if (f.engagementScore >= 1.0) score += 20;
      else score += 10;
    } else {
      // Launch but fading without engagement = penalty
      score -= 30;
    }
  }

  // === ACCELERATION (additional to growthSlope) ===
  if (!f.isSpike || f.isLaunch) { // Don't reward spike acceleration
    if (f.accel3 > 200) score += 20;
    else if (f.accel3 > 50) score += 8;
    else if (f.accel3 < -200) score -= 25;
    else if (f.accel3 < -50) score -= 12;
  }

  // === AGE/RECENCY ===
  if (f.isNew) {
    if (f.postReleaseDays >= 7) score += 20;
    else if (f.postReleaseDays >= 3) score += 10;
    // New game with declining velocity but high engagement = staying power
    if (f.velocityTrend < 1.0 && f.engagementScore >= 2.0 && f.growthSlope >= 0) score += 40;
    // Very new games (1-3 days) with strong signals AND positive growth
    if (f.days <= 3 && f.recent3 > 200 && f.engagementScore >= 1.5 && f.growthSlope > 0) score += 30;
  } else {
    if (f.days <= 7) score += 15;
    else if (f.days <= 14) score += 10;
    else if (f.days <= 30) score += 5;
    // Old game penalties
    if (f.days > 150) score -= 30;
    else if (f.days > 90) score -= 15;
    // Near eligibility limit stalling
    if (f.visits > 22000 && f.velocityTrend < 1.05) score -= 40;
    // But if near limit AND strong growth, that's good
    if (f.visits > 22000 && f.velocityTrend >= 1.2 && f.engagementScore >= 1.0) score += 20;
  }

  // === WEEK TYPE ADJUSTMENTS ===
  switch (weekType) {
    case 'viral':
      // More breakouts, reward velocity and new games
      if (f.recent3 > 200) score += 25;
      if (f.velocityTrend > 1.2) score += 20;
      if (f.isNew) score += 20;
      if (f.engagementScore >= 1.0) score += 15;
      break;

    case 'normal':
      // Balanced - reward sustained growth
      if (!f.isNew && f.velocityTrend >= 1.5) score += 20;
      if (f.growthSlopeReliable && f.growthSlope > 20) score += 15;
      break;

    case 'quiet':
      // Fewer breakouts - need strong signals
      if (f.recent3 < 300) score -= 50;
      if (f.recent3 < 200) score -= 80;
      // But reward strong sustained growth highly
      if (!f.isNew && f.velocityTrend >= 2.0 && f.engagementScore >= 1.0) score += 50;
      if (f.growthSlopeReliable && f.growthSlope > 50 && f.engagementScore >= 1.0) score += 40;
      // Engagement critical in quiet weeks
      if (f.engagementScore >= 2.0) score += 40;
      else if (f.engagementScore >= 1.5) score += 30;
      else if (f.engagementScore >= 1.0) score += 15;
      // New games need very strong signals
      if (f.isNew) {
        if (f.recent3 < 500) score -= 50;
        if (f.engagementScore < 1.5) score -= 40;
      }
      break;

    case 'nothing':
      score = -1000;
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

  // Determine max picks and threshold by week type
  let maxPicks = 10;
  let minScore = 100;

  switch (weekType) {
    case 'nothing':
      maxPicks = 0;
      break;
    case 'quiet':
      maxPicks = 4;
      minScore = 180;
      break;
    case 'normal':
      maxPicks = 8;
      minScore = 130;
      break;
    case 'viral':
      maxPicks = 10;
      minScore = 70;
      break;
  }

  const filtered = scored.filter(s => s.score >= minScore);
  const picks = filtered.slice(0, maxPicks).map(s => s.id);

  console.log(JSON.stringify({ ranked: picks }));
}

main();
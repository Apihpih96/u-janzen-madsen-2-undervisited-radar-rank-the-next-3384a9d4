import { readFileSync } from 'fs';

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

const snapshot: Snapshot = JSON.parse(readFileSync('/home/hatch/workspace/makefun/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4-kit/examples/input/p01.in', 'utf-8'));
const expected = JSON.parse(readFileSync('/home/hatch/workspace/makefun/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4-kit/examples/reference/p01.out', 'utf-8'));
const breakouts = new Set(expected.breakouts);

function computeFeatures(game: Game) {
  const d = game.daily_visits;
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

  let growthSlope = 0;
  let growthSlopeReliable = false;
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
    }
  }

  const prev3 = d.slice(-6, -3).reduce((a, b) => a + b, 0) / 3;
  const accel3 = recent3 - prev3;

  const favRatio = game.visits > 0 ? game.favorites / game.visits : 0;
  const session = game.avg_session_min;
  const days = game.days_since_release;
  const visits = game.visits;

  const engagementScore = Math.min(favRatio * 10, 2) + Math.min(session / 20, 1.5);

  return {
    recent3, recent7, early7, spikeRatio, spikePenalty: 1,
    cv7, cv3, velocityTrend, growthSlope, growthSlopeReliable,
    accel3, favRatio, session, days, visits, isNew, postReleaseDays, engagementScore
  };
}

function detectWeekType(games: Game[]): 'nothing' | 'quiet' | 'normal' | 'viral' {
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

function scoreGame(game: Game, weekType: string): number {
  const f = computeFeatures(game);
  const cv = f.isNew ? f.cv3 : f.cv7;

  let spikePenalty = 1;
  if (f.spikeRatio > 10) spikePenalty = 0.1;
  else if (f.spikeRatio > 5) spikePenalty = 0.2;
  else if (f.spikeRatio > 3) spikePenalty = 0.4;
  else if (f.spikeRatio > 2) spikePenalty = 0.7;

  // === BASELINE: small constant + minor velocity component ===
  let score = 80 + Math.min(f.recent7, 300) * 0.25;

  // === HARD FILTERS ===
  score *= spikePenalty;

  if (cv > 1.0) score *= 0.3;
  else if (cv > 0.7) score *= 0.5;
  else if (cv > 0.5) score *= 0.7;
  else if (cv < 0.25) score *= 1.1;

  if (f.recent3 < 50) score *= 0.1;
  else if (f.recent3 < 100) score *= 0.2;
  else if (f.recent3 < 200) score *= 0.4;
  else if (f.recent3 < 300) score *= 0.6;
  else if (f.recent3 < 400) score *= 0.8;

  if (f.accel3 < -200) score *= 0.3;
  else if (f.accel3 < -50) score *= 0.6;

  if (!f.isNew && f.days > 90 && f.velocityTrend < 1.1) score *= 0.4;
  if (!f.isNew && f.days > 150) score *= 0.5;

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

  if (f.accel3 > 200) score *= 1.15;
  else if (f.accel3 > 50) score *= 1.05;

  // === ENGAGEMENT ===
  if (f.isNew) {
    if (f.engagementScore >= 2.0) score *= 1.6;
    else if (f.engagementScore >= 1.5) score *= 1.5;
    else if (f.engagementScore >= 1.0) score *= 1.3;
    else if (f.engagementScore >= 0.5) score *= 1.1;
    if (f.session > 20 && f.favRatio > 0.04) score *= 1.15;
    if (f.session > 15 && f.favRatio > 0.05) score *= 1.1;
  } else {
    if (f.velocityTrend > 1.05) {
      if (f.engagementScore >= 2.0) score *= 1.3;
      else if (f.engagementScore >= 1.5) score *= 1.2;
      else if (f.engagementScore >= 1.0) score *= 1.1;
      else if (f.engagementScore >= 0.5) score *= 1.05;
    }
  }

  // === NEW GAME SPECIFIC ===
  if (f.isNew) {
    if (f.recent3 > 400 && cv < 0.3 && f.velocityTrend > 1.0 && f.engagementScore >= 1.0) score *= 1.3;
    else if (f.recent3 > 200 && cv < 0.4 && f.velocityTrend > 1.0 && f.engagementScore >= 0.8) score *= 1.15;
    else if (f.recent3 > 100 && cv < 0.5 && f.velocityTrend > 1.0) score *= 1.05;

    if (f.velocityTrend < 1.0 && f.engagementScore >= 1.2) score *= 1.4;
  }

  // === RECENCY ===
  if (f.days <= 7) score *= 1.1;
  else if (f.days <= 14) score *= 1.05;
  else if (f.days <= 30) score *= 1.02;

  // === WEEK-TYPE ADJUSTMENTS ===
  switch (weekType) {
    case 'viral':
      if (f.recent3 > 100) score *= 1.15;
      if (!f.isNew && f.velocityTrend > 1.0) score *= 1.1;
      if (f.isNew) score *= 1.1;
      if (f.engagementScore >= 1.0) score *= 1.1;
      break;

    case 'normal':
      if (!f.isNew && f.velocityTrend >= 1.3) score *= 1.1;
      if (f.growthSlopeReliable && f.growthSlope > 20) score *= 1.05;
      break;

    case 'quiet':
      if (f.recent3 < 400) score *= 0.5;
      if (f.recent3 < 300) score *= 0.25;
      if (f.recent3 < 200) score *= 0.1;
      if (!f.isNew && f.velocityTrend < 1.2) score *= 0.4;
      if (f.isNew && f.velocityTrend < 1.0 && f.engagementScore < 1.2) score *= 0.5;
      if (!f.isNew && f.velocityTrend >= 2.0 && f.engagementScore >= 1.0) score *= 1.5;
      if (f.growthSlopeReliable && f.growthSlope > 50 && f.engagementScore >= 1.0) score *= 1.3;
      if (f.engagementScore >= 1.5) score *= 1.3;
      else if (f.engagementScore >= 1.0) score *= 1.15;
      if (f.isNew) {
        if (f.recent3 < 500) score *= 0.5;
        if (f.engagementScore < 1.0) score *= 0.5;
      }
      break;
  }

  return Math.max(0, score);
}

const weekType = detectWeekType(snapshot.games);
console.log(`Week type: ${weekType}`);

const eligible = snapshot.games.filter(g => g.visits < 25000);

const scored = eligible.map(g => ({
  id: g.id,
  score: scoreGame(g, weekType),
  isBreakout: breakouts.has(g.id)
}));

scored.sort((a, b) => b.score - a.score);

console.log("\n=== TOP 20 SCORED ===");
scored.slice(0, 20).forEach((s, i) => {
  console.log(`${i+1}. ${s.id}: score=${s.score.toFixed(1)}, breakout=${s.isBreakout}`);
});

console.log("\n=== BREAKOUTS RANK ===");
scored.filter(s => s.isBreakout).forEach((s, i) => {
  const rank = scored.findIndex(x => x.id === s.id) + 1;
  console.log(`${s.id}: rank=${rank}, score=${s.score.toFixed(1)}`);
});
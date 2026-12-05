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
    id: game.id,
    isBreakout: breakouts.has(game.id),
    recent3,
    recent7,
    early7,
    spikeRatio,
    cv7,
    cv3,
    velocityTrend,
    growthSlope,
    growthSlopeReliable,
    accel3,
    favRatio,
    session,
    days,
    visits,
    isNew,
    postReleaseDays,
    engagementScore,
  };
}

const features = snapshot.games.filter(g => g.visits < 25000).map(computeFeatures);

// Print breakouts first
console.log("=== BREAKOUTS ===");
features.filter(f => f.isBreakout).forEach(f => {
  console.log(`${f.id}: recent3=${f.recent3.toFixed(1)}, recent7=${f.recent7.toFixed(1)}, early7=${f.early7.toFixed(1)}, spikeRatio=${f.spikeRatio.toFixed(2)}, cv7=${f.cv7.toFixed(3)}, cv3=${f.cv3.toFixed(3)}, velTrend=${f.velocityTrend.toFixed(2)}, growthSlope=${f.growthSlope.toFixed(1)}, reliable=${f.growthSlopeReliable}, accel3=${f.accel3.toFixed(1)}, favRatio=${f.favRatio.toFixed(4)}, session=${f.session.toFixed(1)}, days=${f.days}, visits=${f.visits}, isNew=${f.isNew}, postDays=${f.postReleaseDays}, engagement=${f.engagementScore.toFixed(2)}`);
});

console.log("\n=== NON-BREAKOUTS (top 20 by recent3) ===");
features.filter(f => !f.isBreakout).sort((a,b) => b.recent3 - a.recent3).slice(0, 20).forEach(f => {
  console.log(`${f.id}: recent3=${f.recent3.toFixed(1)}, recent7=${f.recent7.toFixed(1)}, early7=${f.early7.toFixed(1)}, spikeRatio=${f.spikeRatio.toFixed(2)}, cv7=${f.cv7.toFixed(3)}, cv3=${f.cv3.toFixed(3)}, velTrend=${f.velocityTrend.toFixed(2)}, growthSlope=${f.growthSlope.toFixed(1)}, reliable=${f.growthSlopeReliable}, accel3=${f.accel3.toFixed(1)}, favRatio=${f.favRatio.toFixed(4)}, session=${f.session.toFixed(1)}, days=${f.days}, visits=${f.visits}, isNew=${f.isNew}, postDays=${f.postReleaseDays}, engagement=${f.engagementScore.toFixed(2)}`);
});

console.log("\n=== NON-BREAKOUTS (high engagement) ===");
features.filter(f => !f.isBreakout && f.engagementScore > 1.5).sort((a,b) => b.engagementScore - a.engagementScore).slice(0, 10).forEach(f => {
  console.log(`${f.id}: recent3=${f.recent3.toFixed(1)}, recent7=${f.recent7.toFixed(1)}, early7=${f.early7.toFixed(1)}, spikeRatio=${f.spikeRatio.toFixed(2)}, cv7=${f.cv7.toFixed(3)}, cv3=${f.cv3.toFixed(3)}, velTrend=${f.velocityTrend.toFixed(2)}, growthSlope=${f.growthSlope.toFixed(1)}, reliable=${f.growthSlopeReliable}, accel3=${f.accel3.toFixed(1)}, favRatio=${f.favRatio.toFixed(4)}, session=${f.session.toFixed(1)}, days=${f.days}, visits=${f.visits}, isNew=${f.isNew}, postDays=${f.postReleaseDays}, engagement=${f.engagementScore.toFixed(2)}`);
});
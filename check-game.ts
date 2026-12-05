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

const snapshot = JSON.parse(readFileSync('/home/hatch/workspace/makefun/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4-kit/examples/input/p01.in', 'utf-8'));

const game = snapshot.games.find(g => g.id === 'g5207');
if (!game) {
  console.log("Not found");
  process.exit(1);
}

console.log(JSON.stringify(game, null, 2));

const d = game.daily_visits;
console.log("\nDaily visits:", d);
console.log("Sum:", d.reduce((a,b) => a+b, 0));
console.log("Visits field:", game.visits);

const recent3 = d.slice(-3).reduce((a, b) => a + b, 0) / 3;
const recent7 = d.slice(-7).reduce((a, b) => a + b, 0) / 7;
const early7 = d.slice(0, 7).reduce((a, b) => a + b, 0) / 7;
console.log("recent3:", recent3, "recent7:", recent7, "early7:", early7);
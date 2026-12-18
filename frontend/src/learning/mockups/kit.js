// Owner: B. Shared kit for the overview mockups: sprite rendering + one demo save game.
// Mockups are static design studies, not app code: open /src/learning/mockups/ in the dev server.
import { SPRITES, HEROES, HERO_BASE, EINSTEIN } from "./sprites.gen.js";

/** An SVG string for a grid sprite. px = rendered size of the whole sprite. */
export function svg(grid, palette, px = 64, extra = "") {
  const w = grid[0].length, h = grid.length;
  let r = "";
  grid.forEach((row, y) => [...row].forEach((ch, x) => {
    if (ch !== "." && palette[ch]) r += `<rect x="${x}" y="${y}" width="1.02" height="1.02" fill="${palette[ch]}"/>`;
  }));
  return `<svg width="${px}" height="${(px * h) / w}" viewBox="0 0 ${w} ${h}" shape-rendering="crispEdges" ${extra}>${r}</svg>`;
}
export const tile = (name, px = 32) => svg(SPRITES[name][0], SPRITES[name][1], px);
export const hero = (cls, px = 64) => svg(HEROES[cls].grid, { ...HERO_BASE, ...HEROES[cls].palette }, px);
export const einstein = (mood = "idle", px = 64) => svg(EINSTEIN.grid, { ...EINSTEIN.base, ...EINSTEIN.mood[mood] }, px);

export const RARITY = { common: "#c9c9d6", uncommon: "#5fd068", rare: "#4ea8de", epic: "#b46ef0", legendary: "#f2c14e" };
export const KIND = { weapon: "⚔", armor: "🛡", trinket: "◆", tome: "📕", potion: "⚗" };

/** Regions as in world.ts, with a demo progress per region. */
export const REGIONS = [
  { id: "foundations", name: "The Heartlands", color: "#6aa84f", mastered: 5, total: 6, deco: "house", home: false },
  { id: "math", name: "Mount Axiom", color: "#8d8d9b", mastered: 6, total: 9, deco: "mountain", home: false },
  { id: "tools", name: "Tinker's Cove", color: "#d9b26f", mastered: 2, total: 3, deco: "house", home: false },
  { id: "classical", name: "The Old Kingdom", color: "#9bc26b", mastered: 4, total: 12, deco: "tower", home: false, gaps: 1 },
  { id: "deep-learning", name: "The Deep Forest", color: "#2f6b3a", mastered: 3, total: 11, deco: "pine", home: false },
  { id: "rl", name: "Gambler's Wastes", color: "#d8a657", mastered: 1, total: 6, deco: "cactus", home: true },
  { id: "agents", name: "Summoners' Spire", color: "#6d5a8c", mastered: 0, total: 6, deco: "crystal", home: false, fog: true },
  { id: "vision", name: "Crystal Lakes", color: "#8fc7d9", mastered: 0, total: 7, deco: "crystal", home: false, fog: true },
  { id: "life-science", name: "Verdant Marsh", color: "#4f8a6b", mastered: 0, total: 5, deco: "mushroom", home: false, fog: true },
  { id: "physical-ai", name: "Clockwork Peaks", color: "#9a6b4f", mastered: 2, total: 6, deco: "gear", home: true },
  { id: "side-quest", name: "The Wandering Isles", color: "#c9a0dc", mastered: 1, total: 4, deco: "crystal", home: false },
];

export const DEMO = {
  today: "Fri 18 Dec",
  hero: { name: "Chaspi", cls: "artificer", clsName: "Artificer", spec: "Golemsmith", level: 7, xp: 2310, into: 210, need: 700 },
  stats: { INT: 9, WIS: 7, ARC: 5, CUN: 4, VIT: 3, CRF: 11 },
  streak: 6,
  talents: [
    { name: "Steady Hands", lv: 1, on: true }, { name: "Discipline", lv: 2, on: true },
    { name: "Survey Drone", lv: 4, on: true }, { name: "Masterwork Gears", lv: 6, on: true },
  ],
  items: [
    { name: "Crown of Many Heads", kind: "armor", rarity: "epic", stat: "ARC", flavor: "Eight heads are better than one." },
    { name: "Chain-Rule Gauntlets", kind: "armor", rarity: "rare", stat: "ARC", flavor: "Pass the blame backward, link by link." },
    { name: "Kalman Compass", kind: "trinket", rarity: "rare", stat: "CRF", flavor: "Points where you probably are, and how sure it is." },
    { name: "Boots of Steepest Descent", kind: "armor", rarity: "uncommon", stat: "WIS", flavor: "Mind the step size." },
    { name: "Prism of Principal Components", kind: "trinket", rarity: "uncommon", stat: "WIS", flavor: "Splits any light into its strongest directions." },
    { name: "Governor's Gyroscope", kind: "trinket", rarity: "uncommon", stat: "CRF", flavor: "Keeps anything upright, given feedback." },
    { name: "Tome of Matrices", kind: "tome", rarity: "common", stat: "INT", flavor: "Every spell is secretly a matmul." },
    { name: "Dice of Chance", kind: "trinket", rarity: "common", stat: "INT", flavor: "Fair dice. Probably." },
  ],
  // the study plan for today (planner.py output, shaped for display)
  plan: [
    { kind: "review", title: "Daily quiz", detail: "5 cards", min: 10, done: true },
    { kind: "learn", title: "Cross-Validation", detail: "for: Bias-variance & regularization", min: 30, done: true },
    { kind: "learn", title: "Regularization", detail: "for: Bias-variance & regularization", min: 30, done: false, now: true },
    { kind: "work", title: "Linear regression from scratch", detail: "assignment chunk 2/3", min: 60, done: false },
  ],
  budget: 130,
  deadlines: [
    { title: "Linear regression from scratch", course: "ML I", due: "10 Jan", days: 23, progress: 0.55, status: "on_track", boss: "The Least-Squares Golem" },
    { title: "CNN from scratch", course: "Deep Learning", due: "14 Jan", days: 27, progress: 0.1, status: "uses_buffer", boss: "The Kernel Hydra" },
    { title: "Bias-variance & regularization", course: "ML I", due: "17 Jan", days: 30, progress: 0.2, status: "on_track", boss: "The Overfit Ogre" },
    { title: "SVMs & trees", course: "ML I", due: "24 Jan", days: 37, progress: 0, status: "at_risk", boss: "The Margin Wraith" },
  ],
  gaps: ["Bias-Variance Tradeoff"],
  quests: [
    { title: "Regularization", why: "today's plan", region: "classical", xp: 75 },
    { title: "Bias-Variance Tradeoff", why: "gap from your interview", region: "classical", xp: 50 },
    { title: "Policy Gradient", why: "next on your Golemsmith path", region: "rl", xp: 100 },
    { title: "Explainable AI", why: "side quest you designed", region: "side-quest", xp: 60 },
  ],
  einstein: "Regularization next, apprentice. 30 minutes, then the golem awaits. Even gradient descent takes small steps.",
  week: [ // minutes studied, last 7 days
    { d: "Sa", m: 40 }, { d: "Su", m: 0 }, { d: "Mo", m: 95 }, { d: "Tu", m: 80 }, { d: "We", m: 120 }, { d: "Th", m: 60 }, { d: "Fr", m: 40 },
  ],
};

export const pct = (a, b) => Math.round((100 * a) / Math.max(1, b));
export const STATUS = { on_track: ["#5fd068", "on track"], uses_buffer: ["#f2c14e", "using buffer"], at_risk: ["#e84a5f", "at risk"], done: ["#9a98c3", "done"] };

/** Page chrome shared by every mockup: back link + title. */
export function chrome(title, subtitle) {
  const bar = document.createElement("div");
  bar.className = "mk-bar";
  bar.innerHTML = `<a href="./">← all mockups</a><b>${title}</b><span>${subtitle}</span>`;
  document.body.prepend(bar);
}

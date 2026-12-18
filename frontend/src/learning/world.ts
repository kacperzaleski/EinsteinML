// Owner: B. Turns the concept graph into a tile world: one themed region per domain,
// one landmark per concept, prerequisite edges become roads. Deterministic: same graph, same map.
import type { Graph } from "../shared/types";

export const TILE = 16;
export const W = 72; // tiles
export const H = 48;
export const WORLD_W = W * TILE;
export const WORLD_H = H * TILE;

export interface Theme {
  name: string; blurb: string; base: string; alt: string;
  deco: string[]; center: [number, number]; // tile coords
}

export const THEMES: Record<string, Theme> = {
  foundations: { name: "The Heartlands", blurb: "Where every journey starts.", base: "#6aa84f", alt: "#78b85a", deco: ["tree", "house"], center: [36, 24] },
  math: { name: "Mount Axiom", blurb: "Cold peaks of pure reason.", base: "#8d8d9b", alt: "#9a9aa8", deco: ["mountain"], center: [36, 8] },
  tools: { name: "Tinker's Cove", blurb: "Where the tools are forged.", base: "#d9b26f", alt: "#e0bc7c", deco: ["house"], center: [22, 12] },
  classical: { name: "The Old Kingdom", blurb: "Proven runes, ancient castles.", base: "#9bc26b", alt: "#a6cb78", deco: ["tree", "tower"], center: [53, 13] },
  "deep-learning": { name: "The Deep Forest", blurb: "Layers upon layers of trees.", base: "#2f6b3a", alt: "#36753f", deco: ["pine", "pine", "mushroom"], center: [54, 31] },
  rl: { name: "Gambler's Wastes", blurb: "Try, fail, collect reward.", base: "#d8a657", alt: "#cf9b4b", deco: ["cactus"], center: [22, 35] },
  agents: { name: "Summoners' Spire", blurb: "Spirits that plan and act.", base: "#6d5a8c", alt: "#76629a", deco: ["tower", "crystal"], center: [65, 22] },
  vision: { name: "Crystal Lakes", blurb: "Everything here reflects light.", base: "#8fc7d9", alt: "#9fd1e0", deco: ["crystal"], center: [40, 41] },
  "life-science": { name: "Verdant Marsh", blurb: "Life, folded and sequenced.", base: "#4f8a6b", alt: "#5a9675", deco: ["mushroom", "tree"], center: [9, 28] },
  "side-quest": { name: "The Wandering Isles", blurb: "Quests you chose for yourself.", base: "#c9a0dc", alt: "#d3ade4", deco: ["crystal", "tree"], center: [64, 41] },
  "physical-ai": { name: "Clockwork Peaks", blurb: "Golems learning to walk.", base: "#9a6b4f", alt: "#a5755a", deco: ["gear", "mountain"], center: [9, 11] },
};
const OCEAN = { base: "#2b4c7e", alt: "#2f5387" };
const FALLBACK = { base: "#7a7a5a", alt: "#85856a", deco: ["tree"] };

export function theme(domain: string): Theme {
  return THEMES[domain] ?? { name: domain, blurb: "Uncharted lands.", ...FALLBACK, center: [36, 24] };
}

/** Stable pseudo-random in [0, 1) per (x, y, salt). */
export function hash(x: number, y: number, s = 0): number {
  let h = (x * 374761393 + y * 668265263 + s * 1442695041) | 0;
  h = Math.imul(h ^ (h >>> 13), 1274126177);
  return ((h ^ (h >>> 16)) >>> 0) / 4294967296;
}

export interface World {
  domains: string[];
  owner: (string | null)[]; // region domain per tile (y * W + x), null = ocean
  centers: Record<string, [number, number]>; // world units
  nodes: Record<string, { x: number; y: number }>; // world units (tile center)
  depth: Record<string, number>;
}

export function depths(g: Graph): Record<string, number> {
  const parents: Record<string, string[]> = {};
  for (const e of g.edges) (parents[e.concept] ??= []).push(e.prereq);
  const memo: Record<string, number> = {};
  const d = (c: string): number => {
    if (c in memo) return memo[c];
    memo[c] = 0; // cycle guard
    memo[c] = 1 + Math.max(-1, ...(parents[c] ?? []).map(d));
    return memo[c];
  };
  g.concepts.forEach((c) => d(c.id));
  return memo;
}

export function buildWorld(g: Graph): World {
  const byDomain: Record<string, string[]> = {};
  for (const c of g.concepts) (byDomain[c.domain] ??= []).push(c.id);
  const domains = Object.keys(byDomain);

  // Region seeds: known themes have a fixed spot; new domains go on a ring.
  const seed: Record<string, [number, number]> = {};
  domains.forEach((d, i) => {
    seed[d] = THEMES[d]?.center ?? [36 + Math.round(28 * Math.cos(i * 2.4)), 24 + Math.round(18 * Math.sin(i * 2.4))];
  });
  const weight = (d: string) => 0.8 + Math.sqrt(byDomain[d].length) / 3;

  // Weighted Voronoi with noisy borders; far from every seed (or at the edge) = ocean.
  const owner: (string | null)[] = new Array(W * H).fill(null);
  for (let y = 0; y < H; y++)
    for (let x = 0; x < W; x++) {
      if (x < 1 || y < 1 || x >= W - 1 || y >= H - 1) continue;
      let best: string | null = null, bestD = Infinity;
      for (const d of domains) {
        const [sx, sy] = seed[d];
        const dist = Math.hypot(x - sx, (y - sy) * 1.15) / weight(d) + hash(x, y, 7) * 1.4;
        if (dist < bestD) { bestD = dist; best = d; }
      }
      owner[y * W + x] = bestD < 8.5 + hash(x >> 2, y >> 2, 3) * 1.5 ? best : null;
    }

  // Landmarks: shallow concepts near the region's heart, spaced apart so labels fit.
  const depth = depths(g);
  const nodes: World["nodes"] = {};
  const centers: World["centers"] = {};
  for (const d of domains) {
    const [sx, sy] = seed[d];
    centers[d] = [(sx + 0.5) * TILE, (sy + 0.5) * TILE];
    const inner: [number, number][] = [];
    for (let y = 1; y < H - 1; y++)
      for (let x = 1; x < W - 1; x++) {
        const same = (xx: number, yy: number) => owner[yy * W + xx] === d;
        if (same(x, y) && same(x - 1, y) && same(x + 1, y) && same(x, y - 1) && same(x, y + 1)) inner.push([x, y]);
      }
    inner.sort((a, b) => Math.hypot(a[0] - sx, a[1] - sy) - Math.hypot(b[0] - sx, b[1] - sy) || hash(a[0], a[1]) - hash(b[0], b[1]));
    const todo = [...byDomain[d]].sort((a, b) => depth[a] - depth[b] || a.localeCompare(b));
    const taken: [number, number][] = [];
    for (const gap of [4, 3, 2, 1]) {
      for (const [x, y] of inner) {
        if (taken.length >= todo.length) break;
        if (taken.every(([tx, ty]) => Math.max(Math.abs(tx - x), Math.abs(ty - y)) >= gap)) taken.push([x, y]);
      }
      if (taken.length >= todo.length) break;
    }
    todo.forEach((id, i) => {
      const [x, y] = taken[i] ?? [sx + (i % 3) - 1, sy + Math.floor(i / 3)];
      nodes[id] = { x: (x + 0.5) * TILE, y: (y + 0.5) * TILE };
    });
  }
  return { domains, owner, centers, nodes, depth };
}

/** Horizontal runs of tiles with the same fill, to keep the SVG small. */
export function tileRuns(world: World, fillFor: (domain: string | null, x: number, y: number) => string | null) {
  const runs: { x: number; y: number; w: number; fill: string }[] = [];
  for (let y = 0; y < H; y++) {
    let x = 0;
    while (x < W) {
      const f = fillFor(world.owner[y * W + x], x, y);
      let end = x + 1;
      while (end < W && fillFor(world.owner[y * W + end], end, y) === f) end++;
      if (f) runs.push({ x, y, w: end - x, fill: f });
      x = end;
    }
  }
  return runs;
}

export function tileFill(domain: string | null, x: number, y: number): string {
  const t = domain ? theme(domain) : OCEAN;
  return hash(x, y, 1) < 0.3 ? t.alt : t.base;
}

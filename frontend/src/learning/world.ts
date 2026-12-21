// Owner: B. Turns the concept graph into a tile world: one themed region per domain,
// one landmark per concept, prerequisite edges become roads. Deterministic: same graph, same map.
// The world is a journey: regions run left to right in prerequisite order, and so do the landmarks inside each region.
import type { Graph } from "../shared/types";

export const TILE = 16;
export const H = 36; // tiles; the width grows with the number of regions
export const WORLD_H = H * TILE;

export interface Theme {
  name: string; blurb: string; base: string; alt: string;
  deco: string[];
}

export const THEMES: Record<string, Theme> = {
  foundations: { name: "The Heartlands", blurb: "Where every journey starts.", base: "#6aa84f", alt: "#78b85a", deco: ["tree", "house"] },
  math: { name: "Mount Axiom", blurb: "Cold peaks of pure reason.", base: "#8d8d9b", alt: "#9a9aa8", deco: ["mountain"] },
  tools: { name: "Tinker's Cove", blurb: "Where the tools are forged.", base: "#d9b26f", alt: "#e0bc7c", deco: ["house"] },
  classical: { name: "The Old Kingdom", blurb: "Proven runes, ancient castles.", base: "#9bc26b", alt: "#a6cb78", deco: ["tree", "tower"] },
  "deep-learning": { name: "The Deep Forest", blurb: "Layers upon layers of trees.", base: "#2f6b3a", alt: "#36753f", deco: ["pine", "pine", "mushroom"] },
  rl: { name: "Gambler's Wastes", blurb: "Try, fail, collect reward.", base: "#d8a657", alt: "#cf9b4b", deco: ["cactus"] },
  agents: { name: "Summoners' Spire", blurb: "Spirits that plan and act.", base: "#6d5a8c", alt: "#76629a", deco: ["tower", "crystal"] },
  vision: { name: "Crystal Lakes", blurb: "Everything here reflects light.", base: "#8fc7d9", alt: "#9fd1e0", deco: ["crystal"] },
  "life-science": { name: "Verdant Marsh", blurb: "Life, folded and sequenced.", base: "#4f8a6b", alt: "#5a9675", deco: ["mushroom", "tree"] },
  "side-quest": { name: "The Wandering Isles", blurb: "Quests you chose for yourself.", base: "#c9a0dc", alt: "#d3ade4", deco: ["crystal", "tree"] },
  "physical-ai": { name: "Clockwork Peaks", blurb: "Golems learning to walk.", base: "#9a6b4f", alt: "#a5755a", deco: ["gear", "mountain"] },
};
const OCEAN = { base: "#2b4c7e", alt: "#2f5387" };
const FALLBACK = { base: "#7a7a5a", alt: "#85856a", deco: ["tree"] };

export function theme(domain: string): Theme {
  return THEMES[domain] ?? { name: domain, blurb: "Uncharted lands.", ...FALLBACK };
}

/** Stable pseudo-random in [0, 1) per (x, y, salt). */
export function hash(x: number, y: number, s = 0): number {
  let h = (x * 374761393 + y * 668265263 + s * 1442695041) | 0;
  h = Math.imul(h ^ (h >>> 13), 1274126177);
  return ((h ^ (h >>> 16)) >>> 0) / 4294967296;
}

export interface World {
  w: number; // tiles
  domains: string[]; // in travel order, left to right
  owner: (string | null)[]; // region domain per tile (y * w + x), null = ocean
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

/** Regions in travel order: a region comes after the regions it needs; ties (and cycles) go shallowest first. */
export function travelOrder(g: Graph, depth: Record<string, number>): string[] {
  const byDomain: Record<string, number[]> = {};
  const domainOf: Record<string, string> = {};
  for (const c of g.concepts) { (byDomain[c.domain] ??= []).push(depth[c.id]); domainOf[c.id] = c.domain; }
  const mean = (d: string) => byDomain[d].reduce((a, b) => a + b, 0) / byDomain[d].length;
  const net: Record<string, number> = {}; // "a>b": edges a->b minus edges b->a
  for (const e of g.edges) {
    const a = domainOf[e.prereq], b = domainOf[e.concept];
    if (!a || !b || a === b) continue;
    net[`${a}>${b}`] = (net[`${a}>${b}`] ?? 0) + 1;
    net[`${b}>${a}`] = (net[`${b}>${a}`] ?? 0) - 1;
  }
  const left = Object.keys(byDomain).sort((a, b) => mean(a) - mean(b) || a.localeCompare(b));
  const order: string[] = [];
  while (left.length) {
    const ready = left.findIndex((d) => left.every((o) => o === d || (net[`${o}>${d}`] ?? 0) <= 0));
    order.push(...left.splice(Math.max(0, ready), 1));
  }
  return order;
}

export function buildWorld(g: Graph): World {
  const byDomain: Record<string, string[]> = {};
  for (const c of g.concepts) (byDomain[c.domain] ??= []).push(c.id);
  const depth = depths(g);
  const domains = travelOrder(g, depth);

  // Region seeds: one after the other, bigger regions get more room, winding gently up and down.
  const weight = (d: string) => 0.8 + Math.sqrt(byDomain[d].length) / 3;
  const seed: Record<string, [number, number]> = {};
  const rim = (d?: string) => (d ? 3.4 * weight(d) : 0) + 2; // sea around the first and last region
  let x0 = rim(domains[0]);
  domains.forEach((d, i) => {
    const half = 4.6 * weight(d);
    seed[d] = [Math.round(x0 + half), H / 2 + (i % 2 ? 5 : -5)];
    x0 += 2 * half;
  });
  const w = Math.ceil(x0 + rim(domains[domains.length - 1]));

  // Weighted Voronoi with noisy borders; far from every seed (or at the edge) = ocean.
  const owner: (string | null)[] = new Array(w * H).fill(null);
  for (let y = 1; y < H - 1; y++)
    for (let x = 1; x < w - 1; x++) {
      let best: string | null = null, bestD = Infinity;
      for (const d of domains) {
        const [sx, sy] = seed[d];
        const dist = Math.hypot(x - sx, (y - sy) * 1.15) / weight(d) + hash(x, y, 7) * 0.8;
        if (dist < bestD) { bestD = dist; best = d; }
      }
      owner[y * w + x] = bestD < 7 + hash(x >> 2, y >> 2, 3) * 1.5 ? best : null;
    }

  // Landmarks: spots spaced apart so labels fit, then handed out left to right, prerequisites first.
  const nodes: World["nodes"] = {};
  const centers: World["centers"] = {};
  for (const d of domains) {
    const [sx, sy] = seed[d];
    centers[d] = [(sx + 0.5) * TILE, (sy + 0.5) * TILE];
    const same = (x: number, y: number) => owner[y * w + x] === d;
    const inner: [number, number][] = [];
    for (let y = 1; y < H - 1; y++)
      for (let x = 1; x < w - 1; x++)
        if (same(x, y) && same(x - 1, y) && same(x + 1, y) && same(x, y - 1) && same(x, y + 1)) inner.push([x, y]);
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
    taken.sort((a, b) => a[0] - b[0] || a[1] - b[1]);
    todo.forEach((id, i) => {
      const [x, y] = taken[i] ?? [sx + (i % 3) - 1, sy + Math.floor(i / 3)];
      nodes[id] = { x: (x + 0.5) * TILE, y: (y + 0.5) * TILE };
    });
  }
  return { w, domains, owner, centers, nodes, depth };
}

/** Horizontal runs of tiles with the same fill, to keep the SVG small. */
export function tileRuns(world: World, fillFor: (domain: string | null, x: number, y: number) => string | null) {
  const runs: { x: number; y: number; w: number; fill: string }[] = [];
  for (let y = 0; y < H; y++) {
    let x = 0;
    while (x < world.w) {
      const f = fillFor(world.owner[y * world.w + x], x, y);
      let end = x + 1;
      while (end < world.w && fillFor(world.owner[y * world.w + end], end, y) === f) end++;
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

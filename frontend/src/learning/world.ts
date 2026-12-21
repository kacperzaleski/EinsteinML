// Owner: B. Turns the concept graph into a tile world: one themed region per domain,
// one landmark per concept, prerequisite edges become roads. Deterministic: same graph, same map.
// The world is a journey: regions run left to right in prerequisite order, and so do the landmarks inside each region.
import type { Graph } from "../shared/types";

export const TILE = 16;
export const H = 36; // tiles; the width grows with the number of regions
export const WORLD_H = H * TILE;

export interface Theme {
  name: string; // fantasy name (game flavor)
  official: string; // the curriculum module it stands for
  base: string; alt: string; deco: string[];
}

type Look = [name: string, base: string, alt: string, deco: string[]];
// Look per curriculum module, keyed by the last part of its JKU id, so the Bachelor and Master version of a module
// match. Only names and scenery are invented; which courses belong where comes from the Studienhandbuch.
const LOOKS: Record<string, Look> = {
  "ai-basics-and-practical-training": ["The Heartlands", "#6aa84f", "#78b85a", ["tree", "house"]],
  mathematics: ["Mount Axiom", "#8d8d9b", "#9a9aa8", ["mountain"]],
  "mathematical-foundations": ["Rune Peaks", "#7c86a8", "#8892b4", ["mountain", "crystal"]],
  "computer-science": ["Tinker's Cove", "#d9b26f", "#e0bc7c", ["house"]],
  "data-science": ["Data Delta", "#5fa8a0", "#6cb5ad", ["tree", "house"]],
  "computer-and-data-science": ["Port Compile", "#c98f5a", "#d29a66", ["house", "tower"]],
  "machine-learning-and-perception": ["The Deep Forest", "#2f6b3a", "#36753f", ["pine", "pine", "mushroom"]],
  "knowledge-representation-and-reasoning": ["The Old Kingdom", "#9bc26b", "#a6cb78", ["tree", "tower"]],
  "symbolic-ai": ["Logic Spire", "#6d5a8c", "#76629a", ["tower", "crystal"]],
  "ai-for-simulation": ["Crystal Lakes", "#8fc7d9", "#9fd1e0", ["crystal"]],
  "embedded-intelligence-and-signal-processing": ["Clockwork Hills", "#9a6b4f", "#a5755a", ["gear"]],
  mechatronics: ["Gearworks", "#a87f5f", "#b3896a", ["gear", "house"]],
  "ai-and-life-sciences": ["Verdant Marsh", "#4f8a6b", "#5a9675", ["mushroom", "tree"]],
  "life-sciences": ["Herb Gardens", "#7fae4f", "#8bba5b", ["mushroom", "tree"]],
  "ai-and-society": ["Council City", "#c4a484", "#cdae90", ["house", "tower"]],
  "gender-studies": ["Agora", "#d08fa0", "#d99cac", ["house", "tree"]],
  "seminar-and-practical-training": ["Guild Hall", "#b08a4a", "#ba9556", ["house", "tower"]],
  "special-topics": ["Curio Bazaar", "#b46a8c", "#be7698", ["house", "crystal"]],
  miscellaneous: ["The Wilds", "#d8a657", "#cf9b4b", ["cactus"]],
  "bachelor-s-thesis": ["Bachelor's Gate", "#e0c65a", "#e8d06a", ["tower"]],
  "master-s-thesis-seminar": ["Master's Gate", "#e0c65a", "#e8d06a", ["tower"]],
  "side-quest": ["The Wandering Isles", "#c9a0dc", "#d3ade4", ["crystal", "tree"]],
};
const OCEAN = { base: "#2b4c7e", alt: "#2f5387" };
const ELECTIVE = "/area-of-specialization/";

export function theme(domain: string): Theme {
  const key = domain.split("/").pop()!;
  const words = key.replace(/-s-/g, "'s ").replace(/-/g, " ").replace(/^./, (c) => c.toUpperCase())
    .replace(/\b(ai)\b/gi, "AI");
  const [name, base, alt, deco] = LOOKS[key] ?? [words, "#7a7a5a", "#85856a", ["tree"]];
  return { name, official: words + (domain.includes(ELECTIVE) ? " (elective pool)" : ""), base, alt, deco };
}

// ---- which part of the curriculum to show ----
export type Part = "ai-bsc" | "ai-msc" | "all";
export const PARTS: { id: Part; label: string }[] = [
  { id: "ai-bsc", label: "Bachelor" }, { id: "ai-msc", label: "Master" }, { id: "all", label: "Both" }];
export const partOf = (domain: string): Part => (domain.startsWith("ai-bsc/") ? "ai-bsc" : domain.startsWith("ai-msc/") ? "ai-msc" : "all");

/** The graph cut down to one program. Side quests belong to every part. */
export function graphPart(g: Graph, part: Part): Graph {
  if (part === "all") return g;
  const concepts = g.concepts.filter((c) => partOf(c.domain) === part || partOf(c.domain) === "all");
  const ids = new Set(concepts.map((c) => c.id));
  return { concepts, edges: g.edges.filter((e) => ids.has(e.prereq) && ids.has(e.concept)) };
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

/** Regions in travel order. Bachelor before Master; in each: compulsory modules by recommended year, then the elective
 *  tracks, then the elective pools, then the thesis. Side quests last. Prerequisites between regions always win. */
export function travelOrder(g: Graph): string[] {
  const years: Record<string, number[]> = {};
  const domainOf: Record<string, string> = {};
  for (const c of g.concepts) {
    domainOf[c.id] = c.domain;
    (years[c.domain] ??= []).push(...(c.year ? [c.year] : []));
  }
  const mean = (d: string) => (years[d].length ? years[d].reduce((a, b) => a + b, 0) / years[d].length : 9);
  const stage = (d: string) => (d.includes("thesis") ? 3 : d.includes(ELECTIVE) ? 2 : d.includes("/elective-tracks/") ? 1 : 0);
  const program = (d: string) => ["ai-bsc", "ai-msc", "all"].indexOf(partOf(d));
  const needs = new Set<string>(); // "a>b": region b has a course that builds on one in region a
  for (const e of g.edges) needs.add(`${domainOf[e.prereq]}>${domainOf[e.concept]}`);
  const left = Object.keys(years).sort((a, b) =>
    program(a) - program(b) || stage(a) - stage(b) || mean(a) - mean(b) || a.localeCompare(b));
  const order: string[] = [];
  while (left.length) {
    const ready = left.findIndex((d) => left.every((o) => o === d || !needs.has(`${o}>${d}`) || needs.has(`${d}>${o}`)));
    order.push(...left.splice(Math.max(0, ready), 1));
  }
  return order;
}

export function buildWorld(g: Graph): World {
  const byDomain: Record<string, string[]> = {};
  for (const c of g.concepts) (byDomain[c.domain] ??= []).push(c.id);
  const depth = depths(g);
  const domains = travelOrder(g);
  const year = Object.fromEntries(g.concepts.map((c) => [c.id, c.year ?? 9]));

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
    const todo = [...byDomain[d]].sort((a, b) => year[a] - year[b] || depth[a] - depth[b] || a.localeCompare(b));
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

/** One SVG path per color (rows of same-colored tiles merged): thousands of tiles, a few dozen elements. */
export function tilePaths(world: World, fillFor: (domain: string | null, x: number, y: number) => string | null) {
  const paths: Record<string, string> = {};
  for (let y = 0; y < H; y++) {
    let x = 0;
    while (x < world.w) {
      const f = fillFor(world.owner[y * world.w + x], x, y);
      let end = x + 1;
      while (end < world.w && fillFor(world.owner[y * world.w + end], end, y) === f) end++;
      if (f) paths[f] = (paths[f] ?? "") + `M${x * TILE},${y * TILE}h${(end - x) * TILE}v${TILE}h${-(end - x) * TILE}z`;
      x = end;
    }
  }
  return Object.entries(paths).map(([fill, d]) => ({ fill, d }));
}

const fills: Record<string, Theme> = {};
export function tileFill(domain: string | null, x: number, y: number): string {
  const t = domain ? (fills[domain] ??= theme(domain)) : OCEAN;
  return hash(x, y, 1) < 0.3 ? t.alt : t.base;
}

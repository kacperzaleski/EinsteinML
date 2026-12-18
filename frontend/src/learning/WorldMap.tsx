// Owner: B. The concept graph in disguise: a zoomable tile world.
// Zoomed out: themed regions (one per domain) with progress. Zoomed in: one landmark per concept,
// prerequisite edges as roads, fog over regions you haven't discovered yet.
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { ConceptState, GraphView } from "../shared/types";
import type { Profile } from "./rpg";
import { SpriteDefs } from "./sprites";
import { TILE, W, H, WORLD_W, WORLD_H, buildWorld, hash, theme, tileFill, tileRuns } from "./world";

const LANDMARK: Record<ConceptState, string> = {
  mastered: "flag", learning: "tent", in_course: "castle", gap: "quest", unknown: "ruin",
};

const short = (name: string) => (name.length > 15 ? `${name.slice(0, 14)}…` : name);

interface Props {
  view: GraphView;
  profile: Profile;
  selected: string | null;
  onSelect: (conceptId: string | null) => void;
  focus: { id: string; n: number } | null; // fly to a concept; n changes to re-trigger
}

export default function WorldMap({ view, profile, selected, onSelect, focus }: Props) {
  const world = useMemo(() => buildWorld(view.graph), [view.graph]);
  const state = useMemo(() => Object.fromEntries(view.statuses.map((s) => [s.concept_id, s.state])) as Record<string, ConceptState>, [view]);
  const names = useMemo(() => Object.fromEntries(view.graph.concepts.map((c) => [c.id, c.name])), [view]);
  const focusDomains = new Set(profile.hero_class?.focus_domains ?? []);
  const quests = new Set(profile.quests.slice(0, 3));

  // A region is discovered once anything in it is known, or it's the hero's class focus / the start.
  const discovered = useMemo(() => {
    const s = new Set<string>(["foundations", ...focusDomains, ...profile.revealed_domains]);
    for (const c of view.graph.concepts) if (state[c.id] !== "unknown") s.add(c.domain);
    return s;
  }, [view, state, profile.hero_class]);

  const ground = useMemo(() => tileRuns(world, tileFill), [world]);
  const fog = useMemo(() => tileRuns(world, (d) => (d && !discovered.has(d) ? "fog" : null)), [world, discovered]);
  const deco = useMemo(() => {
    const occupied = new Set(Object.values(world.nodes).map((n) => `${Math.floor(n.x / TILE)},${Math.floor(n.y / TILE)}`));
    const out: { x: number; y: number; spr: string }[] = [];
    for (let y = 0; y < H; y++)
      for (let x = 0; x < W; x++) {
        const d = world.owner[y * W + x];
        const near = [-1, 0, 1].some((dx) => [-1, 0, 1].some((dy) => occupied.has(`${x + dx},${y + dy}`)));
        if (near) continue;
        if (!d) { if (hash(x, y, 9) < 0.04) out.push({ x, y, spr: "wave" }); continue; }
        if (hash(x, y, 5) < 0.09) {
          const opts = theme(d).deco;
          out.push({ x, y, spr: opts[Math.floor(hash(x, y, 6) * opts.length)] });
        }
      }
    return out;
  }, [world]);

  // ---- pan & zoom ----
  const svgRef = useRef<SVGSVGElement>(null);
  const [t, setT] = useState({ x: 0, y: 0, k: 1 });
  const [anim, setAnim] = useState(false);
  const fitK = useRef(1);
  const drag = useRef<{ x: number; y: number; tx: number; ty: number; moved: boolean } | null>(null);
  const size = () => svgRef.current!.getBoundingClientRect();

  const fit = useCallback(() => {
    const r = size();
    const k = Math.min(r.width / WORLD_W, r.height / WORLD_H);
    fitK.current = k;
    return { k, x: (r.width - WORLD_W * k) / 2, y: (r.height - WORLD_H * k) / 2 };
  }, []);
  const flyTo = useCallback((wx: number, wy: number, k: number) => {
    const r = size();
    setAnim(true);
    setT({ k, x: r.width / 2 - wx * k, y: r.height / 2 - wy * k });
    window.setTimeout(() => setAnim(false), 550);
  }, []);
  useEffect(() => setT(fit()), [fit]);

  useEffect(() => {
    if (!focus || !world.nodes[focus.id]) return;
    const n = world.nodes[focus.id];
    flyTo(n.x, n.y, fitK.current * 3);
  }, [focus, world, flyTo]);

  useEffect(() => {
    const el = svgRef.current!;
    const onWheel = (e: WheelEvent) => {
      e.preventDefault();
      const r = el.getBoundingClientRect();
      const cx = e.clientX - r.left, cy = e.clientY - r.top;
      setT((p) => {
        const k = Math.min(fitK.current * 6, Math.max(fitK.current * 0.8, p.k * (e.deltaY < 0 ? 1.15 : 1 / 1.15)));
        const f = k / p.k;
        return { k, x: cx - (cx - p.x) * f, y: cy - (cy - p.y) * f };
      });
    };
    el.addEventListener("wheel", onWheel, { passive: false });
    return () => el.removeEventListener("wheel", onWheel);
  }, []);

  const zoomBy = (f: number) => {
    const r = size();
    setT((p) => {
      const k = Math.min(fitK.current * 6, Math.max(fitK.current * 0.8, p.k * f));
      const cx = r.width / 2, cy = r.height / 2, ff = k / p.k;
      return { k, x: cx - (cx - p.x) * ff, y: cy - (cy - p.y) * ff };
    });
  };

  const detail = t.k >= fitK.current * 1.7;
  const toWorld = (clientX: number, clientY: number) => {
    const r = size();
    return { x: (clientX - r.left - t.x) / t.k, y: (clientY - r.top - t.y) / t.k };
  };

  const onBackgroundClick = (e: React.MouseEvent) => {
    if (drag.current?.moved) return;
    if (detail) { onSelect(null); return; }
    const p = toWorld(e.clientX, e.clientY);
    const d = world.owner[Math.floor(p.y / TILE) * W + Math.floor(p.x / TILE)];
    if (d) flyTo(world.centers[d][0], world.centers[d][1], fitK.current * 2.6);
  };

  // ---- hero & roads ----
  const heroAt = profile.position && world.nodes[profile.position]
    ? world.nodes[profile.position]
    : { x: world.centers.foundations?.[0] ?? WORLD_W / 2, y: world.centers.foundations?.[1] ?? WORLD_H / 2 };
  const related = new Set<string>();
  if (selected) for (const e of view.graph.edges) if (e.concept === selected || e.prereq === selected) { related.add(e.prereq); related.add(e.concept); }

  const regionStats = (d: string) => {
    const ids = view.graph.concepts.filter((c) => c.domain === d).map((c) => c.id);
    return { done: ids.filter((id) => state[id] === "mastered").length, total: ids.length, gaps: ids.filter((id) => state[id] === "gap").length };
  };

  return (
    <div className="world">
      <svg ref={svgRef} className="world-svg" onClick={onBackgroundClick}
        onPointerDown={(e) => { drag.current = { x: e.clientX, y: e.clientY, tx: t.x, ty: t.y, moved: false }; }}
        onPointerMove={(e) => {
          const d = drag.current;
          if (!d || e.buttons !== 1) return;
          if (Math.abs(e.clientX - d.x) + Math.abs(e.clientY - d.y) > 4) d.moved = true;
          if (d.moved) setT((p) => ({ ...p, x: d.tx + e.clientX - d.x, y: d.ty + e.clientY - d.y }));
        }}
        onPointerUp={() => { window.setTimeout(() => { drag.current = null; }, 0); }}>
        <SpriteDefs heroClass={profile.hero_class?.id} />
        <rect width="100%" height="100%" fill="#2b4c7e" />
        <g style={{ transform: `translate(${t.x}px, ${t.y}px) scale(${t.k})`, transformOrigin: "0 0", transition: anim ? "transform .5s ease" : "none" }}
          shapeRendering="crispEdges">
          {ground.map((r) => <rect key={`g${r.x},${r.y}`} x={r.x * TILE} y={r.y * TILE} width={r.w * TILE} height={TILE} fill={r.fill} />)}
          {deco.map((d) => <use key={`d${d.x},${d.y}`} href={`#spr-${d.spr}`} x={d.x * TILE + 2} y={d.y * TILE + 2} width={TILE - 4} height={TILE - 4} opacity={0.85} />)}

          {/* roads = prerequisite edges */}
          <g shapeRendering="auto">
            {view.graph.edges.map((e) => {
              const a = world.nodes[e.prereq], b = world.nodes[e.concept];
              if (!a || !b) return null;
              const hot = selected && related.has(e.prereq) && related.has(e.concept) && (e.prereq === selected || e.concept === selected);
              const known = state[e.prereq] !== "unknown" && state[e.concept] !== "unknown";
              if (!hot && !known) return null;
              return <line key={`${e.prereq}>${e.concept}`} x1={a.x} y1={a.y} x2={b.x} y2={b.y}
                stroke={hot ? "#f2c14e" : "#e8d8b0"} strokeWidth={hot ? 3 : 2} strokeDasharray="4 3"
                opacity={hot ? 1 : detail ? 0.3 : 0.12} />;
            })}
          </g>

          {fog.map((r) => <rect key={`f${r.x},${r.y}`} x={r.x * TILE} y={r.y * TILE} width={r.w * TILE} height={TILE} fill="#0d0d1f" opacity={0.55} />)}

          {/* landmarks */}
          {view.graph.concepts.map((c) => {
            const n = world.nodes[c.id];
            if (!n) return null;
            const s = state[c.id];
            const sz = s === "unknown" ? TILE : TILE * 1.4;
            return (
              <g key={c.id} className="landmark" onClick={(e) => { e.stopPropagation(); if (!drag.current?.moved) onSelect(c.id); }}>
                <title>{s === "unknown" && selected !== c.id ? "???" : names[c.id]}</title>
                {selected === c.id && <rect x={n.x - sz / 2 - 3} y={n.y - sz / 2 - 3} width={sz + 6} height={sz + 6} fill="none" stroke="#f2c14e" strokeWidth={2} />}
                <use href={`#spr-${LANDMARK[s]}`} x={n.x - sz / 2} y={n.y - sz / 2} width={sz} height={sz} opacity={s === "unknown" ? 0.6 : 1}
                  className={s === "gap" ? "pulse" : undefined} />
                {quests.has(c.id) && <text x={n.x} y={n.y - sz / 2 - 2} textAnchor="middle" fontSize={9} fill="#f2c14e">★</text>}
                {detail && (s !== "unknown" || selected === c.id || related.has(c.id)) && (
                  <text x={n.x} y={n.y + sz / 2 + 7} textAnchor="middle" fontSize={5.5} className="label">{short(names[c.id])}</text>
                )}
              </g>
            );
          })}

          {/* the hero */}
          <use href="#spr-hero" x={heroAt.x - TILE * 1.6} y={heroAt.y - TILE * 1.4} width={TILE * 1.4} height={TILE * 1.4} className="bob" />

          {/* region names */}
          {world.domains.map((d) => {
            const [x, y] = world.centers[d];
            const th = theme(d), st = regionStats(d), known = discovered.has(d);
            return (
              <g key={d} pointerEvents="none" opacity={detail ? 0.35 : 1}>
                <text x={x} y={y - 20} textAnchor="middle" fontSize={detail ? 9 : 15} className="region-label">
                  {known ? th.name : "???"}{focusDomains.has(d) ? " ⚑" : ""}
                </text>
                {!detail && (
                  <text x={x} y={y - 6} textAnchor="middle" fontSize={8} className="region-sub">
                    {known ? `${st.done}/${st.total} mastered${st.gaps ? ` · ${st.gaps}!` : ""}` : "uncharted"}
                  </text>
                )}
              </g>
            );
          })}
        </g>
      </svg>
      <div className="world-controls">
        <button className="ghost" onClick={() => zoomBy(1.4)}>+</button>
        <button className="ghost" onClick={() => zoomBy(1 / 1.4)}>−</button>
        <button className="ghost" onClick={() => { setAnim(true); setT(fit()); window.setTimeout(() => setAnim(false), 550); }}>World</button>
      </div>
      <div className="world-hint muted">{detail ? "click a landmark · drag to move" : "click a region to zoom in · scroll to zoom"}</div>
    </div>
  );
}

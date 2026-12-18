// Owner: B. Path screen: side-scrolling overworld map (worlds left -> right), with inline drill-down check.
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { ScreenProps } from "../shared/screen";
import { heroSprite, SpriteRects } from "./sprites";
import { rpgApi } from "./rpg";
import "./game.css";

type PState = "assumed" | "known" | "partial" | "gap" | "unchecked" | null;
interface PNode { id: string; kind: "topic" | "subtask" | "deliverable"; label: string; state: PState; due: string | null; frontier: boolean; lecture: string | null; world?: string | null }
interface PathData { nodes: PNode[]; edges: { source: string; target: string }[]; next: string[] }
interface DrillStep { drill_id: string; done: false; topic_id: string; topic_name: string; question: string; depth: number; budget_left: number }
interface DrillDone { drill_id: string; done: true; known: string[]; gaps: string[]; start_here: string[]; explanation: string }
type Drill = DrillStep | DrillDone;

const COLOR: Record<string, string> = { assumed: "#5c8f6a", known: "#2f9e44", partial: "#e8a317", gap: "#d6336c", unchecked: "#adb5bd" };
const color = (s: PState) => COLOR[s ?? "unchecked"];

async function call<R>(path: string, body?: unknown): Promise<R> {
  const r = await fetch(`/api${path}`, body === undefined ? undefined
    : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (!r.ok) throw new Error(`${r.status} ${await r.text()}`);
  return r.json();
}

const CLEARED = new Set(["assumed", "known"]);
const isCleared = (n: PNode) => CLEARED.has(n.state ?? "");
const COL_W = 210, TOP = 80, PAD = 70, ROW = 64;
// Map height grows with the tallest column so levels never squeeze together (set by layout()).
let MAP_H = 520, GROUND = 460;
const WORLD_COLORS = ["#3b6e4a", "#6b5a2e", "#2e5a6b", "#5a3b6b", "#6b3b3b", "#3b4a6b"];
const SKY_COLORS = ["#1f3a5a", "#3a2f4f", "#1f4a4f", "#2f2a4a", "#4a2a2a", "#22304a"];

interface Band { world: string; c0: number; c1: number; x0: number; x1: number; idx: number }

function layout(data: PathData) {
  const ids = new Set(data.nodes.map((n) => n.id));
  const inc: Record<string, string[]> = {};
  for (const e of data.edges) if (ids.has(e.source) && ids.has(e.target)) (inc[e.target] ??= []).push(e.source);
  const depth: Record<string, number> = {};
  const visiting = new Set<string>();
  const d = (id: string): number => {
    if (id in depth) return depth[id];
    if (visiting.has(id)) return 0;
    visiting.add(id);
    let best = 0;
    for (const s of inc[id] ?? []) best = Math.max(best, d(s) + 1);
    visiting.delete(id);
    return (depth[id] = best);
  };
  data.nodes.forEach((n) => d(n.id));
  const maxD = Math.max(0, ...Object.values(depth));
  const cols: PNode[][] = Array.from({ length: maxD + 1 }, () => []);
  for (const n of data.nodes) cols[depth[n.id]].push(n);
  const colIdx: Record<string, number> = {};
  cols.forEach((c, ci) => {
    // keep lanes stable: order by average lane of predecessors, then label
    const lane = (n: PNode) => {
      const ps = (inc[n.id] ?? []).map((p) => colIdx[p] ?? 0);
      return ps.length ? ps.reduce((a, b) => a + b, 0) / ps.length : 0;
    };
    c.sort((a, b) => lane(a) - lane(b) || a.label.localeCompare(b.label));
    c.forEach((n, ri) => (colIdx[n.id] = ri));
    void ci;
  });
  // worlds per column
  let prev = "Path";
  const colWorld = cols.map((c) => {
    const cnt: Record<string, number> = {};
    for (const n of c) if (n.kind === "topic" && n.world) cnt[n.world] = (cnt[n.world] ?? 0) + 1;
    const best = Object.entries(cnt).sort((a, b) => b[1] - a[1])[0];
    if (best) prev = best[0];
    return prev;
  });
  const bands: Band[] = [];
  colWorld.forEach((w, ci) => {
    const last = bands[bands.length - 1];
    if (last && last.world === w) { last.c1 = ci; last.x1 = PAD + (ci + 1) * COL_W; }
    else bands.push({ world: w, c0: ci, c1: ci, x0: ci === 0 ? 0 : PAD + ci * COL_W, x1: PAD + (ci + 1) * COL_W, idx: bands.length });
  });
  if (bands.length) bands[bands.length - 1].x1 += PAD;
  const width = PAD * 2 + cols.length * COL_W;
  const pos: Record<string, { x: number; y: number; col: number }> = {};
  const maxRows = Math.max(1, ...cols.map((c) => c.length));
  GROUND = Math.max(460, TOP + 40 + (maxRows - 1) * ROW + 70);
  MAP_H = GROUND + 70;
  cols.forEach((c, ci) => {
    const span = GROUND - 40 - TOP;
    const step = c.length > 1 ? ROW : 0;
    const start = TOP + (span - step * (c.length - 1)) / 2 + (c.length < maxRows ? Math.sin(ci * 1.3) * 24 : 0);
    c.forEach((n, ri) => { pos[n.id] = { x: PAD + ci * COL_W + COL_W / 2, y: start + ri * step, col: ci }; });
  });
  return { pos, width, bands, colWorld };
}

const trunc = (s: string, n: number) => (s.length > n ? s.slice(0, n - 1) + "…" : s);

function Decor({ b }: { b: Band }) {
  const els = [];
  const w = b.x1 - b.x0;
  const g = WORLD_COLORS[b.idx % WORLD_COLORS.length];
  for (let x = b.x0 + 40, i = 0; x < b.x1 - 40; x += 170, i++) {
    const k = (i + b.idx) % 3;
    if (k === 0) els.push(<g key={`h${x}`} opacity={0.55}><rect x={x} y={GROUND - 30} width={60} height={30} fill={g} /><rect x={x + 12} y={GROUND - 46} width={36} height={16} fill={g} /><rect x={x + 22} y={GROUND - 54} width={16} height={8} fill={g} /></g>);
    else if (k === 1) els.push(<g key={`p${x}`} opacity={0.7}><rect x={x} y={GROUND - 34} width={26} height={34} fill="#2f7d3a" /><rect x={x - 4} y={GROUND - 42} width={34} height={10} fill="#3fa04c" stroke="#11112a" strokeWidth={2} /></g>);
    else els.push(<g key={`c${x}`} opacity={0.5}><rect x={x} y={24 + (i % 2) * 14} width={44} height={12} fill="#e8eef7" /><rect x={x + 10} y={16 + (i % 2) * 14} width={22} height={8} fill="#e8eef7" /></g>);
  }
  return (
    <g>
      <rect x={b.x0} y={0} width={w} height={MAP_H} fill={SKY_COLORS[b.idx % SKY_COLORS.length]} />
      {els}
      <rect x={b.x0} y={GROUND} width={w} height={MAP_H - GROUND} fill={g} />
      {Array.from({ length: Math.ceil(w / 16) }, (_, i) => (
        <rect key={i} x={b.x0 + i * 16} y={GROUND + ((i % 2) ? 8 : 0)} width={16} height={8} fill="#00000033" />
      ))}
      <rect x={b.x0} y={GROUND} width={w} height={3} fill="#11112a" />
      <rect x={b.x0} y={0} width={2} height={MAP_H} fill="#11112a" />
      <text x={b.x0 + 10} y={GROUND + 32} className="path-world">
        <title>{b.world}</title>World {b.idx + 1} · {trunc(b.world, Math.max(10, Math.floor(w / 9)))}
      </text>
    </g>
  );
}

export default function PathScreen({ navigate }: ScreenProps) {
  const [data, setData] = useState<PathData | null>(null);
  const [err, setErr] = useState("");
  const [selected, setSelected] = useState<string | null>(null);
  const [drill, setDrill] = useState<Drill | null>(null);
  const [answer, setAnswer] = useState("");
  const [busy, setBusy] = useState(false);
  const [drillErr, setDrillErr] = useState("");
  const [heroClass, setHeroClass] = useState<string | undefined>(undefined);
  const scrollRef = useRef<HTMLDivElement>(null);
  const [zoom, setZoom] = useState(1);
  const zoomRef = useRef(1);
  const zoomTo = useCallback((z: number, centreX?: number) => {
    const el = scrollRef.current;
    const nz = Math.min(1.6, Math.max(0.12, Math.round(z * 100) / 100));
    const cx = centreX ?? (el ? (el.scrollLeft + el.clientWidth / 2) / zoomRef.current : 0);
    zoomRef.current = nz;
    setZoom(nz);
    requestAnimationFrame(() => { if (el) el.scrollLeft = Math.max(0, cx * nz - el.clientWidth / 2); });
  }, []);
  useEffect(() => {  // Ctrl + mouse wheel zooms (needs a non-passive listener to stop page zoom)
    const el = scrollRef.current;
    if (!el) return;
    const onWheel = (e: WheelEvent) => {
      if (!e.ctrlKey) return;
      e.preventDefault();
      zoomTo(zoomRef.current * (e.deltaY < 0 ? 1.15 : 1 / 1.15));
    };
    el.addEventListener("wheel", onWheel, { passive: false });
    return () => el.removeEventListener("wheel", onWheel);
  });
  const centred = useRef(false);

  const load = useCallback(() => {
    call<PathData>("/path").then((p) => { setData(p); setErr(""); })
      .catch(() => setErr("Couldn't load your path yet. Is the backend running? Try again in a moment."));
  }, []);
  useEffect(load, [load]);
  useEffect(() => { rpgApi.profile().then((p) => setHeroClass(p.character?.class_id)).catch(() => {}); }, []);

  const L = useMemo(() => (data ? layout(data) : null), [data]);
  const byId = useMemo(() => Object.fromEntries((data?.nodes ?? []).map((n) => [n.id, n])), [data]);
  const inputsOf = (id: string) => (data?.edges ?? []).filter((e) => e.target === id).map((e) => byId[e.source]).filter(Boolean);

  const heroId = useMemo(() => {
    if (!data || !L) return null;
    if (data.next[0] && L.pos[data.next[0]]) return data.next[0];
    const open = data.nodes.filter((n) => n.kind === "topic" && !isCleared(n)).sort((a, b) => L.pos[a.id].col - L.pos[b.id].col);
    return open[0]?.id ?? data.nodes[0]?.id ?? null;
  }, [data, L]);
  const heroPos = heroId && L ? L.pos[heroId] : null;

  const scrollToX = (x: number, smooth = true) => {
    const el = scrollRef.current;
    if (el) el.scrollTo({ left: Math.max(0, x * zoomRef.current - el.clientWidth / 2), behavior: smooth ? "smooth" : "auto" });
  };
  useEffect(() => {
    if (heroPos && !centred.current) { centred.current = true; requestAnimationFrame(() => scrollToX(heroPos.x, false)); }
  }, [heroPos]);
  const jumpWorld = (dir: -1 | 1) => {
    const el = scrollRef.current;
    if (!el || !L) return;
    const cx = (el.scrollLeft + el.clientWidth / 2) / zoomRef.current;
    const i = Math.max(0, L.bands.findIndex((b) => cx >= b.x0 && cx < b.x1));
    const t = L.bands[Math.min(L.bands.length - 1, Math.max(0, i + dir))];
    if (t) el.scrollTo({ left: Math.max(t.x0, 0) * zoomRef.current, behavior: "smooth" });
  };

  const select = (id: string) => { setSelected(id); setDrill(null); setAnswer(""); setDrillErr(""); };
  const run = async (p: Promise<Drill>) => {
    setBusy(true); setDrillErr("");
    try {
      const s = await p; setDrill(s); setAnswer("");
      if (s.done) load();
    } catch { setDrillErr("The drill service isn't answering right now. Try again shortly."); }
    finally { setBusy(false); }
  };
  const startDrill = (id: string) => run(call<Drill>("/drill/start", { subtask_id: id }));
  const sendAnswer = (text: string) => { if (drill && !drill.done) run(call<Drill>("/drill/answer", { drill_id: drill.drill_id, answer: text })); };

  const header = (
    <div className="panel">
      <h2>Your path</h2>
      <p className="muted small">Your world map: cleared worlds on the left, boss towers (deliverables) on the right. We ask a hard question first and only drill into prerequisites when you can't answer.</p>
    </div>
  );
  if (err) return <div className="path-screen">{header}<div className="panel">{err} <button className="ghost" onClick={load}>Retry</button></div></div>;
  if (!data || !L) return <div className="path-screen">{header}<div className="panel">loading your path…</div></div>;

  const nextId = data.next[0];
  const sel = selected ? byId[selected] : null;
  const name = (id: string) => byId[id]?.label ?? id;
  const levels = data.nodes.filter((n) => n.kind === "topic");
  const cleared = levels.filter(isCleared).length;
  const heroCol = heroPos?.col ?? 0;
  const heroWorld = L.colWorld[heroCol] ?? "";
  const hero = heroSprite(heroClass);

  return (
    <div className="path-screen">
      {header}
      {nextId && byId[nextId] && (
        <div className="panel path-next">
          Next step: <button onClick={() => select(nextId)}>{byId[nextId].label}</button>
        </div>
      )}
      <div className="panel path-hud">
        <span>Cleared {cleared} / {levels.length} levels</span>
        <div className="path-bar"><div style={{ width: `${levels.length ? (100 * cleared) / levels.length : 0}%` }} /></div>
        <span className="muted small" title={heroWorld}>You are in: {trunc(heroWorld, 32)}</span>
        <span className="path-hud-btns">
          <button className="ghost" onClick={() => jumpWorld(-1)}>◀ behind me</button>
          <button onClick={() => heroPos && scrollToX(heroPos.x)}>Jump to hero</button>
          <button className="ghost" onClick={() => jumpWorld(1)}>ahead ▶</button>
          <button className="ghost" title="Zoom out (Ctrl + wheel)" onClick={() => zoomTo(zoom / 1.25)}>−</button>
          <span className="muted small">{Math.round(zoom * 100)}%</span>
          <button className="ghost" title="Zoom in (Ctrl + wheel)" onClick={() => zoomTo(zoom * 1.25)}>+</button>
          <button className="ghost" onClick={() => zoomTo(scrollRef.current ? Math.max(0.12, scrollRef.current.clientWidth / L.width) : 0.4, L.width / 2)}>Overview</button>
        </span>
      </div>
      <div className="path-body">
        <div className="path-scroll" ref={scrollRef}>
          <svg width={L.width * zoom} height={MAP_H * zoom} viewBox={`0 0 ${L.width} ${MAP_H}`}
            className={`path-svg${zoom < 0.6 ? " far" : ""}`} shapeRendering="crispEdges">
            {L.bands.map((b) => <Decor key={b.idx} b={b} />)}
            {heroPos && <rect x={0} y={0} width={Math.max(0, heroPos.x - COL_W / 2)} height={MAP_H} fill="#0b0b18" opacity={0.35} pointerEvents="none" />}
            {data.edges.map((e, i) => {
              const a = L.pos[e.source], b = L.pos[e.target];
              if (!a || !b) return null;
              const mx = (a.x + b.x) / 2;
              const behind = b.col <= heroCol && isCleared(byId[e.target] ?? ({} as PNode));
              return <path key={i} d={`M${a.x},${a.y} L${mx},${a.y} L${mx},${b.y} L${b.x},${b.y}`} className={`path-road${behind ? " behind" : ""}`} />;
            })}
            {data.nodes.map((n) => {
              const p = L.pos[n.id];
              const done = isCleared(n);
              const behind = p.col < heroCol;
              const cls = `path-node${n.frontier ? " frontier" : ""}${n.id === nextId ? " next" : ""}${n.id === selected ? " sel" : ""}${behind ? " behind" : ""}`;
              if (n.kind === "deliverable") {
                return (
                  <g key={n.id} className={cls} transform={`translate(${p.x},${p.y})`} onClick={() => select(n.id)}>
                    <title>{n.label}{n.due ? ` (due ${n.due})` : ""}</title>
                    <rect x={-26} y={-30} width={52} height={50} fill="#7a6a8a" className="path-box" />
                    {[-26, -12, 2, 16].map((x) => <rect key={x} x={x} y={-40} width={10} height={10} fill="#7a6a8a" stroke="#11112a" strokeWidth={2} />)}
                    <rect x={-8} y={0} width={16} height={20} fill="#11112a" />
                    <rect x={-48} y={24} width={96} height={16} fill={n.due ? "#d6336c" : "#555"} stroke="#11112a" strokeWidth={2} />
                    <text y={35} textAnchor="middle" className="path-banner">{n.due ? `due ${n.due}` : "boss"}</text>
                    <text y={-46} textAnchor="middle" className="path-label">{trunc(n.label, 18)}</text>
                  </g>
                );
              }
              const s = n.kind === "subtask" ? 12 : 18;
              const fill = done ? "#6c8f74" : color(n.state);
              return (
                <g key={n.id} className={cls} transform={`translate(${p.x},${p.y})`} onClick={() => select(n.id)}>
                  <title>{n.label} · {n.state ?? "unchecked"}</title>
                  <rect x={-s} y={-s} width={s * 2} height={s * 2} fill={fill} className="path-box" />
                  {done && <><rect x={s - 2} y={-s - 26} width={3} height={26} fill="#ddd" /><rect x={s + 1} y={-s - 26} width={14} height={9} fill="#5fd068" /></>}
                  {n.state === "partial" && <><rect x={s - 2} y={-s - 18} width={3} height={18} fill="#ddd" /><rect x={s + 1} y={-s - 10} width={12} height={8} fill="#e8a317" /></>}
                  {done && <text y={5} textAnchor="middle" className="path-check">✓</text>}
                  {n.state === "gap" && <text y={5} textAnchor="middle" className="path-check">!</text>}
                  <text y={s + 13} textAnchor="middle" className="path-label">{trunc(n.label, n.kind === "subtask" ? 16 : 20)}</text>
                  {n.id === nextId && <text y={-s - 30} textAnchor="middle" className="path-nexttag">Next step</text>}
                </g>
              );
            })}
            {heroPos && (
              <svg x={heroPos.x - 40} y={heroPos.y - 44} width={32} height={32} viewBox="0 0 16 16" className="path-hero" pointerEvents="none">
                <SpriteRects grid={hero.grid} palette={hero.palette} />
              </svg>
            )}
            {zoom < 0.6 && L.bands.map((b) => {
              const inBand = levels.filter((n) => { const c = L.pos[n.id]?.col ?? -1; return c >= b.c0 && c <= b.c1; });
              const done = inBand.filter(isCleared).length;
              const cx = (b.x0 + b.x1) / 2;
              return (
                <g key={`ov${b.idx}`} className="path-overview" onClick={() => zoomTo(1, cx)}>
                  <title>Zoom into {b.world}</title>
                  <rect x={b.x0 + 8} y={MAP_H / 2 - 90} width={b.x1 - b.x0 - 16} height={180} fill="#11112acc" />
                  <text x={cx} y={MAP_H / 2 - 30} textAnchor="middle" className="path-ov-title">World {b.idx + 1}</text>
                  <text x={cx} y={MAP_H / 2 + 20} textAnchor="middle" className="path-ov-name">{trunc(b.world, 26)}</text>
                  <text x={cx} y={MAP_H / 2 + 70} textAnchor="middle" className="path-ov-stat">{done}/{inBand.length} cleared</text>
                </g>
              );
            })}
          </svg>
        </div>
        <div className="panel path-side">
          {!sel && <p className="muted small">Click a level to see details.</p>}
          {sel && (
            <>
              <h3>{sel.label}</h3>
              <p className="small muted">{sel.kind} · state: <span style={{ color: color(sel.state) }}>{sel.state ?? "unchecked"}</span>{sel.world ? ` · ${sel.world}` : ""}</p>
              {sel.kind === "topic" && (
                <>
                  {sel.lecture && <p className="small">Lecture: {sel.lecture}</p>}
                  <div className="path-actions">
                    <button onClick={() => navigate("interview", { conceptId: sel.id })}>Interview</button>
                    <button className="ghost" onClick={() => navigate("tutor", { conceptId: sel.id })}>Tutor</button>
                  </div>
                </>
              )}
              {sel.kind === "deliverable" && (
                <>
                  {sel.due && <p className="small">Due: {sel.due}</p>}
                  <p className="small">Subtasks:</p>
                  <ul className="small">{inputsOf(sel.id).map((s) => <li key={s.id}><a href="#" onClick={(e) => { e.preventDefault(); select(s.id); }}>{s.label}</a></li>)}</ul>
                </>
              )}
              {sel.kind === "subtask" && (
                <>
                  <p className="small">Topics:</p>
                  <div className="path-chips">{inputsOf(sel.id).map((t) => <span key={t.id} className="path-chip" style={{ borderColor: color(t.state) }}>{t.label}</span>)}</div>
                  {!drill && <button disabled={busy} onClick={() => startDrill(sel.id)}>{busy ? "…" : "Check me"}</button>}
                  {drill && !drill.done && (
                    <div className="path-drill">
                      <p className="small muted">{drill.topic_name} · depth {drill.depth} (depth 0 = the hard question) · budget left {drill.budget_left}</p>
                      <p>{drill.question}</p>
                      <textarea rows={4} value={answer} onChange={(e) => setAnswer(e.target.value)} style={{ width: "100%" }} />
                      <div className="path-actions">
                        <button disabled={busy || !answer.trim()} onClick={() => sendAnswer(answer)}>Answer</button>
                        <button className="ghost" disabled={busy} onClick={() => sendAnswer("I don't know")}>I don't know</button>
                      </div>
                    </div>
                  )}
                  {drill && drill.done && (
                    <div className="path-drill">
                      {drill.explanation && <p className="small">{drill.explanation}</p>}
                      <p className="small">Known:</p>
                      <div className="path-chips">{drill.known.map((id) => <span key={id} className="path-chip" style={{ borderColor: COLOR.known }}>{name(id)}</span>)}</div>
                      <p className="small">Gaps:</p>
                      <div className="path-chips">{drill.gaps.map((id) => <span key={id} className="path-chip" style={{ borderColor: COLOR.gap }}>{name(id)}</span>)}</div>
                      <p className="small">Start here:</p>
                      {drill.start_here.map((id) => (
                        <div key={id} className="path-start">
                          <span className="path-chip" style={{ borderColor: COLOR.partial }}>{name(id)}</span>
                          <button onClick={() => navigate("tutor", { conceptId: id })}>Learn this</button>
                          <button className="ghost" onClick={() => navigate("quiz")}>Quiz</button>
                        </div>
                      ))}
                      <button className="ghost" onClick={() => setDrill(null)}>Check again</button>
                    </div>
                  )}
                  {drillErr && <p className="small" style={{ color: COLOR.gap }}>{drillErr}</p>}
                </>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}

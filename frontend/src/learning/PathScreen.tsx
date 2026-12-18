// Owner: B. Path screen: DAG from topics -> subtasks -> deliverables, with inline drill-down check.
import { useCallback, useEffect, useMemo, useState } from "react";
import type { ScreenProps } from "../shared/screen";
import "./game.css";

type PState = "known" | "partial" | "gap" | "unchecked" | null;
interface PNode { id: string; kind: "topic" | "subtask" | "deliverable"; label: string; state: PState; due: string | null; frontier: boolean; lecture: string | null }
interface PathData { nodes: PNode[]; edges: { source: string; target: string }[]; next: string[] }
interface DrillStep { drill_id: string; done: false; topic_id: string; topic_name: string; question: string; depth: number; budget_left: number }
interface DrillDone { drill_id: string; done: true; known: string[]; gaps: string[]; start_here: string[]; explanation: string }
type Drill = DrillStep | DrillDone;

const COLOR: Record<string, string> = { known: "#2f9e44", partial: "#e8a317", gap: "#d6336c", unchecked: "#adb5bd" };
const color = (s: PState) => COLOR[s ?? "unchecked"];

async function call<R>(path: string, body?: unknown): Promise<R> {
  const r = await fetch(`/api${path}`, body === undefined ? undefined
    : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (!r.ok) throw new Error(`${r.status} ${await r.text()}`);
  return r.json();
}

const COL_W = 230, ROW_H = 74, BOX_W = 180, BOX_H = 48, BOSS_W = 200, BOSS_H = 66, PAD = 20;

function layout(data: PathData) {
  const out: Record<string, string[]> = {};
  for (const e of data.edges) (out[e.source] ??= []).push(e.target);
  const kindOf = Object.fromEntries(data.nodes.map((n) => [n.id, n.kind]));
  const dist: Record<string, number> = {};
  const visiting = new Set<string>();
  const d = (id: string): number => {
    if (id in dist) return dist[id];
    if (kindOf[id] === "deliverable") return (dist[id] = 0);
    if (visiting.has(id)) return 0;
    visiting.add(id);
    let best = -1;
    for (const t of out[id] ?? []) if (t in kindOf) best = Math.max(best, d(t) + 1);
    visiting.delete(id);
    if (best < 0) best = kindOf[id] === "subtask" ? 1 : 2;
    return (dist[id] = best);
  };
  data.nodes.forEach((n) => d(n.id));
  const maxD = Math.max(0, ...Object.values(dist));
  const cols: PNode[][] = Array.from({ length: maxD + 1 }, () => []);
  for (const n of data.nodes) cols[maxD - dist[n.id]].push(n);
  cols.forEach((c) => c.sort((a, b) => a.label.localeCompare(b.label)));
  const maxRows = Math.max(1, ...cols.map((c) => c.length));
  const height = maxRows * ROW_H + PAD * 2;
  const pos: Record<string, { x: number; y: number; w: number; h: number }> = {};
  cols.forEach((c, ci) => {
    const offset = (height - c.length * ROW_H) / 2;
    c.forEach((n, ri) => {
      const boss = n.kind === "deliverable";
      const w = boss ? BOSS_W : BOX_W, h = boss ? BOSS_H : BOX_H;
      pos[n.id] = { x: PAD + ci * COL_W, y: offset + ri * ROW_H + (ROW_H - h) / 2, w, h };
    });
  });
  return { pos, width: PAD * 2 + cols.length * COL_W, height };
}

const trunc = (s: string, n: number) => (s.length > n ? s.slice(0, n - 1) + "…" : s);

export default function PathScreen({ navigate }: ScreenProps) {
  const [data, setData] = useState<PathData | null>(null);
  const [err, setErr] = useState("");
  const [selected, setSelected] = useState<string | null>(null);
  const [drill, setDrill] = useState<Drill | null>(null);
  const [answer, setAnswer] = useState("");
  const [busy, setBusy] = useState(false);
  const [drillErr, setDrillErr] = useState("");

  const load = useCallback(() => {
    call<PathData>("/path").then((p) => { setData(p); setErr(""); })
      .catch(() => setErr("Couldn't load your path yet. Is the backend running? Try again in a moment."));
  }, []);
  useEffect(load, [load]);

  const L = useMemo(() => (data ? layout(data) : null), [data]);
  const byId = useMemo(() => Object.fromEntries((data?.nodes ?? []).map((n) => [n.id, n])), [data]);
  const inputsOf = (id: string) => (data?.edges ?? []).filter((e) => e.target === id).map((e) => byId[e.source]).filter(Boolean);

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
      <p className="muted small">Deliverables on the right. We ask a hard question first and only drill into prerequisites when you can't answer.</p>
    </div>
  );
  if (err) return <div className="path-screen">{header}<div className="panel">{err} <button className="ghost" onClick={load}>Retry</button></div></div>;
  if (!data || !L) return <div className="path-screen">{header}<div className="panel">loading your path…</div></div>;

  const nextId = data.next[0];
  const sel = selected ? byId[selected] : null;
  const name = (id: string) => byId[id]?.label ?? id;

  return (
    <div className="path-screen">
      {header}
      {nextId && byId[nextId] && (
        <div className="panel path-next">
          Next step: <button onClick={() => select(nextId)}>{byId[nextId].label}</button>
        </div>
      )}
      <div className="path-body">
        <div className="path-scroll">
          <svg width={L.width} height={L.height} className="path-svg">
            {data.edges.map((e, i) => {
              const a = L.pos[e.source], b = L.pos[e.target];
              if (!a || !b) return null;
              const x1 = a.x + a.w, y1 = a.y + a.h / 2, x2 = b.x, y2 = b.y + b.h / 2, mx = (x1 + x2) / 2;
              return <path key={i} d={`M${x1},${y1} C${mx},${y1} ${mx},${y2} ${x2},${y2}`} className="path-edge" />;
            })}
            {data.nodes.map((n) => {
              const p = L.pos[n.id];
              const boss = n.kind === "deliverable";
              return (
                <g key={n.id} className={`path-node${n.frontier ? " frontier" : ""}${n.id === nextId ? " next" : ""}${n.id === selected ? " sel" : ""}`}
                  transform={`translate(${p.x},${p.y})`} onClick={() => select(n.id)}>
                  <rect width={p.w} height={p.h} rx={8} fill={color(n.state)} className="path-box" />
                  <text x={p.w / 2} y={boss ? 22 : p.h / 2 + 4} textAnchor="middle" className="path-label">
                    {boss ? "BOSS: " : ""}{trunc(n.label, boss ? 20 : 22)}
                  </text>
                  {boss && n.due && <text x={p.w / 2} y={44} textAnchor="middle" className="path-due">due {n.due}</text>}
                  {n.id === nextId && <text x={p.w / 2} y={-4} textAnchor="middle" className="path-nexttag">Next step</text>}
                </g>
              );
            })}
          </svg>
        </div>
        <div className="panel path-side">
          {!sel && <p className="muted small">Click a node to see details.</p>}
          {sel && (
            <>
              <h3>{sel.label}</h3>
              <p className="small muted">{sel.kind} · state: <span style={{ color: color(sel.state) }}>{sel.state ?? "unchecked"}</span></p>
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

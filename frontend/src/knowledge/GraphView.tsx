// Owner: A. Skill Tree explorer: focus one concept, then expand what's behind it (prerequisites,
// what you've done) and what's ahead (what it unlocks), one step at a time.
import { useEffect, useMemo, useState } from "react";
import { api } from "../shared/api";
import type { ConceptState, ConceptStatus, GraphView as GV } from "../shared/types";
import type { ScreenProps } from "../shared/screen";
import QuestPanel from "./QuestPanel";
import "./graph.css";

const LABEL: Record<ConceptState, string> = {
  mastered: "done", learning: "learning", in_course: "on your path", gap: "gap", unknown: "not started",
};

type Adj = Map<string, string[]>;

function add(m: Adj, k: string, v: string) {
  const l = m.get(k);
  if (l) l.push(v); else m.set(k, [v]);
}

/** BFS layers from `start` along `next`: layer 0 = direct neighbours, each id appears once (nearest layer). */
function layers(start: string, next: Adj, depth: number): string[][] {
  const seen = new Set([start]);
  const out: string[][] = [];
  let frontier = [start];
  for (let d = 0; d < depth && frontier.length; d++) {
    const layer: string[] = [];
    for (const id of frontier) for (const n of next.get(id) ?? []) if (!seen.has(n)) { seen.add(n); layer.push(n); }
    if (!layer.length) break;
    out.push(layer);
    frontier = layer;
  }
  return out;
}

const ALL = 99;

export default function GraphView({ navigate, params }: ScreenProps) {
  const [view, setView] = useState<GV | null>(null);
  const [err, setErr] = useState("");
  const [focus, setFocus] = useState(params?.conceptId ?? "");
  const [trail, setTrail] = useState<string[]>([]);
  const [behind, setBehind] = useState(1);
  const [ahead, setAhead] = useState(1);
  const load = () => api.graphView().then(setView).catch((e) => setErr(String(e)));
  useEffect(() => { load(); }, []);

  const g = useMemo(() => {
    if (!view) return null;
    const parents: Adj = new Map(), children: Adj = new Map();
    for (const e of view.graph.edges) { add(parents, e.concept, e.prereq); add(children, e.prereq, e.concept); }
    const status = new Map<string, ConceptStatus>(view.statuses.map((s) => [s.concept_id, s]));
    const name = new Map(view.graph.concepts.map((c) => [c.id, c.name]));
    const desc = new Map(view.graph.concepts.map((c) => [c.id, c.description]));
    const done = (id: string) => status.get(id)?.state === "mastered";
    // Next up: not done yet, but every direct prerequisite is done.
    const frontier = view.graph.concepts.map((c) => c.id)
      .filter((id) => !done(id) && (parents.get(id) ?? []).every(done));
    return { parents, children, status, name, desc, done, frontier };
  }, [view]);

  useEffect(() => {
    if (!g || focus) return;
    // Prefer a concept with both something behind and something ahead, so both sides show.
    const mid = (id: string) => g.parents.has(id) && g.children.has(id);
    const first = (st: ConceptState) => {
      const xs = view!.statuses.filter((s) => s.state === st).map((s) => s.concept_id);
      return xs.find(mid) ?? xs[0];
    };
    setFocus(first("learning") ?? first("in_course") ?? first("gap") ?? g.frontier[0] ?? "");
  }, [g, focus, view]);

  if (err) return <div className="panel">{err}</div>;
  if (!view || !g || !focus) return <div className="panel">loading…</div>;

  const go = (id: string) => { if (id !== focus) { setTrail([...trail, focus].slice(-12)); setFocus(id); } };
  const back = () => { const t = [...trail]; const p = t.pop(); if (p) { setTrail(t); setFocus(p); } };

  const behindLayers = layers(focus, g.parents, behind);
  const aheadLayers = layers(focus, g.children, ahead);
  const allBehind = layers(focus, g.parents, ALL).flat();
  const allAhead = layers(focus, g.children, ALL).flat();
  const moreBehind = allBehind.length > behindLayers.flat().length;
  const moreAhead = allAhead.length > aheadLayers.flat().length;
  const doneBehind = allBehind.filter(g.done).length;
  const s = g.status.get(focus);
  const st = s?.state ?? "unknown";
  const nm = (id: string) => g.name.get(id) ?? id;
  const mastered = view.statuses.filter((x) => x.state === "mastered").length;

  const Node = ({ id }: { id: string }) => {
    const x = g.status.get(id);
    const state = x?.state ?? "unknown";
    return (
      <button className={`node s-${state}`} onClick={() => go(id)} title={`${nm(id)}: ${LABEL[state]}`}>
        <span className="nm">{nm(id)}</span>
        <span className="lb">{LABEL[state]}{x?.mastery != null ? ` · ${Math.round(x.mastery * 100)}%` : ""}</span>
      </button>
    );
  };

  const Column = ({ ids, title }: { ids: string[]; title: string }) => (
    <div className="col">
      <div className="ch">{title}<span className="muted"> {ids.filter(g.done).length}/{ids.length} done</span></div>
      {ids.sort((a, b) => nm(a).localeCompare(nm(b))).map((id) => <Node key={id} id={id} />)}
    </div>
  );

  return (
    <div className="explorer">
      <div className="panel summary">
        <div><b className="c-mastered">{mastered}</b> done</div>
        <div><b className="c-learning">{g.frontier.length}</b> ready to learn next</div>
        <div><b className="c-muted">{view.statuses.length - mastered - g.frontier.length}</b> further ahead</div>
        <div className="next">
          <span className="muted">Next up:</span>
          {g.frontier.slice(0, 8).map((id) => <button key={id} className="chip" onClick={() => go(id)}>{nm(id)}</button>)}
        </div>
      </div>

      <div className="toolbar">
        <button className="ghost" disabled={!trail.length} onClick={back}>← back</button>
        <select value={focus} onChange={(e) => go(e.target.value)} aria-label="Jump to concept">
          {[...view.graph.concepts].sort((a, b) => a.name.localeCompare(b.name))
            .map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
        </select>
        <span className="grp">Behind
          <button className="ghost" disabled={behind <= 1} onClick={() => setBehind(behind - 1)} aria-label="fewer steps behind">−</button>
          <button className="ghost" disabled={!moreBehind} onClick={() => setBehind(behind + 1)} aria-label="more steps behind">+</button>
        </span>
        <span className="grp">Ahead
          <button className="ghost" disabled={ahead <= 1} onClick={() => setAhead(ahead - 1)} aria-label="fewer steps ahead">−</button>
          <button className="ghost" disabled={!moreAhead} onClick={() => setAhead(ahead + 1)} aria-label="more steps ahead">+</button>
        </span>
        <button className="ghost" onClick={() => { setBehind(ALL); setAhead(ALL); }}>expand all</button>
      </div>

      <div className="lanes">
        {moreBehind && <button className="more" onClick={() => setBehind(behind + 1)}>+ earlier</button>}
        {behindLayers.map((ids, i) => ({ ids, i })).reverse().map(({ ids, i }) => (
          <Column key={`b${i}`} ids={ids} title={i === 0 ? "Needs" : `${i + 1} steps back`} />
        ))}
        {!behindLayers.length && <div className="col empty">Nothing before this: a starting point.</div>}

        <div className={`col focus s-${st}`}>
          <div className="ch">You are here</div>
          <h3>{nm(focus)}</h3>
          <div className="lb">{LABEL[st]}</div>
          <div className="bar"><div style={{ width: `${Math.round((s?.mastery ?? 0) * 100)}%` }} /></div>
          {g.desc.get(focus) && <p>{g.desc.get(focus)}</p>}
          <p className="muted">{doneBehind} of {allBehind.length} prerequisites done · unlocks {allAhead.length}</p>
          {s?.needed_for.length ? <p className="muted">Needed for {s.needed_for.map(nm).join(", ")}</p> : null}
          <p><button onClick={() => navigate("interview", { conceptId: focus })}>Interview me</button></p>
          <p><button className="ghost" onClick={() => navigate("tutor", { conceptId: focus })}>Ask the tutor</button></p>
        </div>

        {aheadLayers.map((ids, i) => (
          <Column key={`a${i}`} ids={ids} title={i === 0 ? "Unlocks" : `${i + 1} steps ahead`} />
        ))}
        {!aheadLayers.length && <div className="col empty">Nothing builds on this yet.</div>}
        {moreAhead && <button className="more" onClick={() => setAhead(ahead + 1)}>+ further</button>}
      </div>

      <QuestPanel from={focus} fromName={nm(focus)} nameOf={nm} onChange={load} onFocus={go}
        onInterview={(id) => navigate("interview", { conceptId: id })} />

      <p className="muted legend">
        {(Object.keys(LABEL) as ConceptState[]).map((k) => <span key={k} className={`c-${k}`}>■ {LABEL[k]} </span>)}
        · click any concept to walk the graph
      </p>
    </div>
  );
}

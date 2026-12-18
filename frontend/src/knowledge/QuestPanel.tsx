// Side quests: ask the agent for a personal branch off the graph, then walk it in the explorer.
// Owner: B's second agent, in A's area with the humans' OK.
import { useEffect, useState } from "react";
import { api } from "../shared/api";
import type { Quest } from "../shared/types";

const STAGES = ["Planning your path…", "Searching papers, videos and articles…", "Checking every link…", "Picking the best ones…"];

export default function QuestPanel({ from, fromName, nameOf, onChange, onFocus, onInterview }: {
  from: string; fromName: string; nameOf: (id: string) => string;
  onChange: () => void; onFocus: (id: string) => void; onInterview: (id: string, question?: string) => void;
}) {
  const [quests, setQuests] = useState<Quest[]>([]);
  const [goal, setGoal] = useState("");
  const [busy, setBusy] = useState(false);
  const [stage, setStage] = useState(0);
  const [err, setErr] = useState("");
  const [open, setOpen] = useState<string | null>(null);

  useEffect(() => { api.quests().then(setQuests).catch(() => {}); }, []);
  useEffect(() => {
    if (!busy) return;
    setStage(0);
    const t = setInterval(() => setStage((s) => Math.min(s + 1, STAGES.length - 1)), 15000);
    return () => clearInterval(t);
  }, [busy]);

  const design = async () => {
    setBusy(true); setErr("");
    try {
      const q = await api.createQuest({ goal, from_concept: from });
      setQuests([...quests, q]); setOpen(q.id); setGoal("");
      onChange();
      if (q.steps[0]) onFocus(q.steps[0].concept_id);
    } catch (e) { setErr(String(e)); } finally { setBusy(false); }
  };
  const remove = async (id: string) => {
    await api.deleteQuest(id);
    setQuests(quests.filter((q) => q.id !== id));
    onChange();
  };

  return (
    <div className="panel quests">
      <h3>Side quests</h3>
      <label htmlFor="quest-goal" className="muted">
        Where do you want to go from <b>{fromName}</b>? A guide designs a path with real papers, videos and articles.
      </label>
      <div className="qrow">
        <input id="quest-goal" value={goal} onChange={(e) => setGoal(e.target.value)} disabled={busy}
          placeholder="e.g. after the explainable-AI lecture, go deeper toward AI safety"
          onKeyDown={(e) => { if (e.key === "Enter" && goal.trim() && !busy) design(); }} />
        <button disabled={busy || !goal.trim()} onClick={design}>{busy ? "Designing…" : "Design quest"}</button>
      </div>
      {busy && <p className="muted">{STAGES[stage]} (usually 30–90 s)</p>}
      {err && <p className="c-gap">{err}</p>}

      {quests.map((q) => (
        <div key={q.id} className="quest">
          <div className="qhead">
            <button className="ghost" onClick={() => setOpen(open === q.id ? null : q.id)} aria-expanded={open === q.id}>
              {open === q.id ? "▾" : "▸"} {q.title}
            </button>
            <span className="muted">{q.steps.length} steps · {q.level}{q.mock ? " · example (no LLM key)" : ""}</span>
            <button className="ghost" onClick={() => remove(q.id)} aria-label={`Abandon quest ${q.title}`}>✕</button>
          </div>
          {open === q.id && (
            <ol className="steps">
              {q.steps.map((s) => (
                <li key={s.concept_id}>
                  <button className="link" onClick={() => onFocus(s.concept_id)}>{s.title}</button>
                  <span className="muted"> · {nameOf(s.concept_id)}</span>
                  <p>{s.summary}</p>
                  {s.resources.map((r) => (
                    <div key={r.url} className="res">
                      <span className={`kind k-${r.kind}`}>{r.kind}</span>{" "}
                      <a href={r.url} target="_blank" rel="noreferrer">{r.title}</a>
                      {r.year ? <span className="muted"> ({r.year})</span> : null}
                      {r.why && <div className="muted">{r.why}</div>}
                    </div>
                  ))}
                  {s.checkpoint && <p className="muted">Checkpoint: {s.checkpoint}</p>}
                  <button className="ghost" onClick={() => onInterview(s.concept_id, s.checkpoint || undefined)}>Take the checkpoint</button>
                </li>
              ))}
            </ol>
          )}
        </div>
      ))}
    </div>
  );
}

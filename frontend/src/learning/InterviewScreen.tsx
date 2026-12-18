// Owner: B. User explains a concept; LLM judge scores it. TODO(B): voice input (Web Speech API), follow-up questions.
import { useEffect, useMemo, useRef, useState } from "react";
import { api } from "../shared/api";
import type { ConceptState, GraphView, InterviewQuestion, InterviewResult } from "../shared/types";
import type { ScreenProps } from "../shared/screen";
import Mentor from "./Mentor";
import type { MentorEvent } from "./mentor";

// Picker groups, most useful first: gaps are the point of the interview.
const GROUPS: { state: ConceptState; label: string }[] = [
  { state: "gap", label: "Knowledge gaps" },
  { state: "in_course", label: "In your courses" },
  { state: "learning", label: "Learning" },
  { state: "mastered", label: "Mastered" },
  { state: "unknown", label: "Other ML concepts" },
];

export default function InterviewScreen({ params, navigate }: ScreenProps) {
  const [event, setEvent] = useState<MentorEvent | null>(null);
  const [view, setView] = useState<GraphView | null>(null);
  const [conceptId, setConceptId] = useState("");
  const [q, setQ] = useState<InterviewQuestion | null>(null);
  const [qErr, setQErr] = useState("");
  const [text, setText] = useState("");
  const [res, setRes] = useState<InterviewResult | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.graphView().then((v) => {
      setView(v);
      const wanted = v.statuses.find((s) => s.concept_id === params.conceptId);
      const first = wanted ?? GROUPS.map((g) => v.statuses.find((s) => s.state === g.state)).find(Boolean);
      if (first) setConceptId(first.concept_id);
    });
  }, []);

  const names = useMemo(
    () => Object.fromEntries(view?.graph.concepts.map((c) => [c.id, c.name]) ?? []),
    [view],
  );

  // One question request per concept the user actually picks (a <select> changes only on a real choice).
  // A quest checkpoint arrives with its own question (params.question): use it once, for that concept.
  const given = useRef(params.question);
  const loadQuestion = (id: string) => {
    setQ(null); setQErr(""); setRes(null); setText("");
    if (!id) return;
    if (given.current && id === params.conceptId) {
      setQ({ concept_id: id, question: given.current });
      given.current = undefined; // "New question" generates a fresh one
      return;
    }
    api.interviewQuestion(id).then(setQ).catch((e) => setQErr(String(e)));
  };
  useEffect(() => loadQuestion(conceptId), [conceptId]);

  const submit = async () => {
    if (!q) return;
    setBusy(true);
    try {
      const r = await api.interviewJudge({ concept_id: conceptId, question: q.question, explanation: text });
      setRes(r);
      setEvent({ type: "interview_result", concept_id: r.concept_id, score: r.score, missing: r.missing_concepts });
    }
    finally { setBusy(false); }
  };

  if (!view) return <div className="panel">loading concepts…</div>;
  const status = view.statuses.find((s) => s.concept_id === conceptId);

  return (
    <>
    <div className="panel">
      <select value={conceptId} onChange={(e) => setConceptId(e.target.value)} disabled={busy}>
        {GROUPS.map(({ state, label }) => {
          const items = view.statuses.filter((s) => s.state === state);
          if (!items.length) return null;
          return (
            <optgroup key={state} label={`${label} (${items.length})`}>
              {items.map((s) => <option key={s.concept_id} value={s.concept_id}>{names[s.concept_id]}</option>)}
            </optgroup>
          );
        })}
      </select>{" "}
      <button className="ghost" disabled={busy || !conceptId} onClick={() => loadQuestion(conceptId)}>New question</button>
      {status?.needed_for.length ? (
        <p className="muted">Needed for: {status.needed_for.map((id) => names[id]).join(", ")}</p>
      ) : null}

      <h3>{qErr ? <span style={{ color: "var(--warn)" }}>{qErr}</span> : q?.question ?? "…"}</h3>
      <textarea rows={8} style={{ width: "100%" }} value={text} onChange={(e) => setText(e.target.value)}
        placeholder="Explain it in your own words…" />
      <p><button disabled={busy || !text || !q} onClick={submit}>{busy ? "Judging…" : "Submit"}</button></p>
      {res && (
        <div>
          <h3>Score {(res.score * 100).toFixed(0)}%</h3>
          <p className="muted">{Object.entries(res.rubric).map(([k, v]) => `${k} ${v}/5`).join(" · ")}</p>
          <p>{res.feedback}</p>
          {res.missing_concepts.length > 0 && (
            <p style={{ color: "var(--gap)" }}>Gaps: {res.missing_concepts.map((id) => names[id] ?? id).join(", ")}</p>
          )}
        </div>
      )}
    </div>
    <Mentor screen="interview" navigate={navigate} event={event} />
    </>
  );
}

// Owner: B. User explains a concept; LLM judge scores it. TODO(B): voice input (Web Speech API), follow-up questions.
import { useEffect, useState } from "react";
import { api } from "../shared/api";
import type { InterviewQuestion, InterviewResult } from "../shared/types";
import type { ScreenProps } from "../shared/screen";

export default function InterviewScreen(_: ScreenProps) {
  const [conceptId, setConceptId] = useState("backpropagation");
  const [q, setQ] = useState<InterviewQuestion | null>(null);
  const [text, setText] = useState("");
  const [res, setRes] = useState<InterviewResult | null>(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => { setRes(null); api.interviewQuestion(conceptId).then(setQ); }, [conceptId]);
  const submit = async () => {
    if (!q) return;
    setBusy(true);
    try { setRes(await api.interviewJudge({ concept_id: conceptId, question: q.question, explanation: text })); }
    finally { setBusy(false); }
  };
  return (
    <div className="panel">
      <input value={conceptId} onChange={(e) => setConceptId(e.target.value)} />
      <h3>{q?.question ?? "…"}</h3>
      <textarea rows={8} style={{ width: "100%" }} value={text} onChange={(e) => setText(e.target.value)} placeholder="Explain it in your own words…" />
      <p><button disabled={busy || !text} onClick={submit}>{busy ? "Judging…" : "Submit"}</button></p>
      {res && (
        <div>
          <h3>Score {(res.score * 100).toFixed(0)}%</h3>
          <p className="muted">{Object.entries(res.rubric).map(([k, v]) => `${k} ${v}/5`).join(" · ")}</p>
          <p>{res.feedback}</p>
          {res.missing_concepts.length > 0 && <p style={{ color: "var(--gap)" }}>Gaps: {res.missing_concepts.join(", ")}</p>}
        </div>
      )}
    </div>
  );
}

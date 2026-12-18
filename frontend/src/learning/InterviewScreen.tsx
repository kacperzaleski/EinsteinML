// Owner: B. User explains a concept; LLM judge scores it. TODO(B): voice input (Web Speech API), follow-up questions.
import { useEffect, useMemo, useRef, useState } from "react";
import { api } from "../shared/api";
import type { ConceptState, GraphView, InterviewQuestion, InterviewResult } from "../shared/types";
import type { ScreenProps } from "../shared/screen";
import Mentor from "./Mentor";
import type { MentorEvent } from "./mentorApi";

interface SpeechAlternative { transcript: string }
interface SpeechResult { 0: SpeechAlternative; length: number }
interface SpeechResultEvent { results: ArrayLike<SpeechResult> }
interface SpeechRecognitionLike {
  lang: string;
  interimResults: boolean;
  onresult: ((event: SpeechResultEvent) => void) | null;
  onerror: (() => void) | null;
  onend: (() => void) | null;
  start(): void;
  stop(): void;
}
type SpeechRecognitionConstructor = new () => SpeechRecognitionLike;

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
  const [listening, setListening] = useState(false);
  const [voiceErr, setVoiceErr] = useState("");
  const recognition = useRef<SpeechRecognitionLike | null>(null);

  useEffect(() => {
    api.graphView().then((v) => {
      setView(v);
      const wanted = v.statuses.find((s) => s.concept_id === params.conceptId);
      const first = wanted ?? GROUPS.map((g) => v.statuses.find((s) => s.state === g.state)).find(Boolean);
      if (first) setConceptId(first.concept_id);
    });
  }, []);
  useEffect(() => () => {
    if (recognition.current) {
      recognition.current.onresult = null;
      recognition.current.onend = null;
      recognition.current.onerror = null;
      recognition.current.stop();
    }
  }, []);

  const names = useMemo(
    () => Object.fromEntries(view?.graph.concepts.map((c) => [c.id, c.name]) ?? []),
    [view],
  );

  // One question request per concept the user actually picks (a <select> changes only on a real choice).
  // A quest checkpoint arrives with its own question (params.question): use it once, for that concept.
  const given = useRef(params.question);
  const loadQuestion = (id: string) => {
    recognition.current?.stop();
    setListening(false);
    setVoiceErr("");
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
    recognition.current?.stop();
    setListening(false);
    setBusy(true);
    try {
      const r = await api.interviewJudge({ concept_id: conceptId, question: q.question, explanation: text });
      setRes(r);
      setEvent({ type: "interview_result", concept_id: r.concept_id, score: r.score, missing: r.missing_concepts });
    }
    finally { setBusy(false); }
  };

  const toggleVoice = () => {
    if (listening) {
      recognition.current?.stop();
      setListening(false);
      return;
    }
    const speechWindow = window as Window & {
      SpeechRecognition?: SpeechRecognitionConstructor;
      webkitSpeechRecognition?: SpeechRecognitionConstructor;
    };
    const Speech = speechWindow.SpeechRecognition ?? speechWindow.webkitSpeechRecognition;
    if (!Speech) {
      setVoiceErr("Voice input is not supported in this browser. You can type your answer instead.");
      return;
    }
    setVoiceErr("");
    const rec = new Speech();
    recognition.current = rec;
    rec.lang = navigator.language || "en-US";
    rec.interimResults = false;
    rec.onresult = (event) => {
      const transcript = Array.from(event.results).map((result) => result[0]?.transcript ?? "").join(" ").trim();
      if (transcript) setText((previous) => [previous.trim(), transcript].filter(Boolean).join(" "));
    };
    rec.onerror = () => { setVoiceErr("Voice input stopped. Check microphone access or type your answer."); setListening(false); };
    rec.onend = () => setListening(false);
    try { rec.start(); setListening(true); }
    catch { setVoiceErr("Could not start voice input. Check microphone access."); }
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
      <p className="small muted">Voice input is optional and uses your browser's speech recognition.</p>
      <button className="ghost" disabled={busy} onClick={toggleVoice}>{listening ? "Stop recording" : "Speak your answer"}</button>
      {voiceErr && <p className="small" style={{ color: "var(--warn)" }}>{voiceErr}</p>}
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

// Owner: B. Daily SM-2 quiz: type your answer, Einstein suggests a rating, you confirm it.
// The confirm step keeps SM-2 honest: the suggestion is pre-selected, never forced.
import { useEffect, useRef, useState } from "react";
import { api } from "../shared/api";
import type { Card } from "../shared/types";
import type { ScreenProps } from "../shared/screen";
import Mentor from "./Mentor";
import type { MentorEvent } from "./mentor";
import { gradeAnswer, type Quality, type QuizGrade } from "./quiz";
import "./game.css";

const RATINGS: [string, Quality, string][] = [
  ["Again", 1, "1"], ["Hard", 3, "2"], ["Good", 4, "3"], ["Easy", 5, "4"],
];

export default function QuizScreen({ navigate }: ScreenProps) {
  const [cards, setCards] = useState<Card[]>([]);
  const [answer, setAnswer] = useState("");
  const [phase, setPhase] = useState<"ask" | "grading" | "reveal">("ask");
  const [grade, setGrade] = useState<QuizGrade | null>(null);
  const [pick, setPick] = useState<Quality | null>(null);
  const [reviewed, setReviewed] = useState(0);
  const [event, setEvent] = useState<MentorEvent | null>(null);
  const box = useRef<HTMLTextAreaElement>(null);
  useEffect(() => { api.quizToday().then(setCards); }, []);
  useEffect(() => { if (phase === "ask") box.current?.focus(); }, [phase, cards]);
  const card = cards[0];

  const submit = async (text: string) => {
    setPhase("grading");
    const g = await gradeAnswer(card.id, text).catch(() => null);
    setGrade(g); setPick(g?.quality ?? null); setPhase("reveal");
  };
  const dontKnow = () => { setAnswer(""); setGrade(null); setPick(1); setPhase("reveal"); };
  const confirm = async (q: Quality) => {
    await api.quizReview(card.id, q);
    const rest = cards.slice(1);
    setCards(rest); setAnswer(""); setGrade(null); setPick(null); setPhase("ask");
    setReviewed(reviewed + 1);
    if (!rest.length) setEvent({ type: "quiz_done", count: reviewed + 1 });
  };
  const onKey = (e: React.KeyboardEvent) => {
    if (phase === "ask" && e.key === "Enter" && (e.ctrlKey || e.metaKey) && answer.trim()) submit(answer);
  };
  useEffect(() => {
    if (phase !== "reveal") return;
    const h = (e: KeyboardEvent) => {
      const r = RATINGS.find(([, , k]) => k === e.key);
      if (r) setPick(r[1]);
      if (e.key === "Enter" && pick) confirm(pick);
    };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  });

  return (
    <>
      {!card ? <div className="panel">No cards due. Come back tomorrow ✨</div> : (
        <div className="panel quiz">
          <p className="muted">{cards.length} due · {card.concept_id}</p>
          <h3>{card.front}</h3>
          {phase !== "reveal" ? (
            <>
              <textarea ref={box} rows={4} placeholder="Your answer… (Ctrl+Enter to submit)" value={answer}
                onChange={(e) => setAnswer(e.target.value)} onKeyDown={onKey} disabled={phase === "grading"} />
              <p>
                <button disabled={!answer.trim() || phase === "grading"} onClick={() => submit(answer)}>
                  {phase === "grading" ? "Einstein is reading…" : "Submit"}
                </button>{" "}
                <button className="ghost" disabled={phase === "grading"} onClick={dontKnow}>I don't know</button>
              </p>
            </>
          ) : (
            <>
              <div className="quiz-compare">
                <div><span className="muted small">Your answer</span><p>{answer || <i className="muted">(no answer)</i>}</p></div>
                <div><span className="muted small">Answer</span><p>{card.back}</p></div>
              </div>
              {grade && (
                <p className="quiz-verdict">
                  <b>Einstein:</b> {grade.why}
                  {grade.by === "keywords" && <span className="muted small"> · rough guess, adjust if it's off</span>}
                </p>
              )}
              <p className="muted small">How well did you know it? {pick ? "Suggested rating is selected. Enter confirms." : "Pick a rating."}</p>
              <p>
                {RATINGS.map(([label, q, key]) => (
                  <button key={label} className={pick === q ? "" : "ghost"} style={{ marginRight: 8 }}
                    onClick={() => (pick === q ? confirm(q) : setPick(q))} title={`key ${key}`}>{label}</button>
                ))}
                <button disabled={!pick} onClick={() => pick && confirm(pick)}>Confirm →</button>
              </p>
            </>
          )}
        </div>
      )}
      <Mentor screen="quiz" navigate={navigate} event={event} />
    </>
  );
}

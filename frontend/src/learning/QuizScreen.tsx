// Owner: B. Daily SM-2 quiz. Two modes, same ending:
//  - "choice" (default): pick 1 of 4. Right first try = Good, right on the 2nd try = Hard, otherwise Again.
//  - "typed": type your answer; Einstein suggests a rating (LLM, else a keyword guess).
// Both end in the same reveal: the explanation (card.back) and a pre-selected rating the student confirms,
// so SM-2 always gets an honest quality. A new mode only needs its own "ask" part.
import { useEffect, useRef, useState } from "react";
import { api } from "../shared/api";
import type { Card } from "../shared/types";
import type { ScreenProps } from "../shared/screen";
import Mentor from "./Mentor";
import type { MentorEvent } from "./mentorApi";
import { getChoices, gradeAnswer, mcQuality, MC_MAX_WRONG, type Choices, type Quality, type QuizMode, type QuizGrade } from "./quiz";
import "./game.css";

const RATINGS: [string, Quality, string][] = [["Again", 1, "1"], ["Hard", 3, "2"], ["Good", 4, "3"], ["Easy", 5, "4"]];
const MC_VERDICT: Record<Quality, string> = {
  4: "Right on the first try. Well reasoned, apprentice.",
  3: "Got there on the second try: worth another look soon.",
  1: "Not this time. Read the explanation; we'll meet this one again tomorrow.",
  5: "",
};

export default function QuizScreen({ navigate }: ScreenProps) {
  const [cards, setCards] = useState<Card[]>([]);
  const [mode, setModeState] = useState<QuizMode>(() => (localStorage.getItem("quizMode") as QuizMode) || "choice");
  const [phase, setPhase] = useState<"ask" | "grading" | "reveal">("ask");
  const [pick, setPick] = useState<Quality | null>(null);
  const [verdict, setVerdict] = useState<QuizGrade | null>(null);
  // typed mode
  const [answer, setAnswer] = useState("");
  // choice mode
  const [choices, setChoices] = useState<Choices | null>(null);
  const [wrong, setWrong] = useState<number[]>([]);
  const [reviewed, setReviewed] = useState(0);
  const [event, setEvent] = useState<MentorEvent | null>(null);
  const box = useRef<HTMLTextAreaElement>(null);
  const card = cards[0];

  useEffect(() => { api.quizToday().then(setCards); }, []);
  useEffect(() => {
    setChoices(null);
    if (card && mode === "choice") getChoices(card.id).then(setChoices).catch(() => setModeState("typed"));
  }, [card?.id, mode]);
  useEffect(() => { if (phase === "ask" && mode === "typed") box.current?.focus(); }, [phase, mode, card?.id]);

  const setMode = (m: QuizMode) => { localStorage.setItem("quizMode", m); setModeState(m); reset(); };
  const reset = () => { setAnswer(""); setWrong([]); setVerdict(null); setPick(null); setPhase("ask"); };
  const reveal = (q: Quality, v: QuizGrade | null) => { setPick(q); setVerdict(v); setPhase("reveal"); };

  const choose = (i: number) => {
    if (!choices || phase !== "ask" || wrong.includes(i)) return;
    if (i === choices.answer) return reveal(mcQuality(wrong.length, true), { quality: mcQuality(wrong.length, true), why: MC_VERDICT[mcQuality(wrong.length, true)], by: "keywords" });
    const w = [...wrong, i];
    setWrong(w);
    if (w.length >= MC_MAX_WRONG) reveal(1, { quality: 1, why: MC_VERDICT[1], by: "keywords" });
  };
  const submitTyped = async () => {
    setPhase("grading");
    const g = await gradeAnswer(card.id, answer).catch(() => null);
    if (g) reveal(g.quality, g); else { setPick(null); setPhase("reveal"); }
  };
  const confirm = async (q: Quality) => {
    await api.quizReview(card.id, q);
    const rest = cards.slice(1);
    setCards(rest); reset();
    setReviewed(reviewed + 1);
    if (!rest.length) setEvent({ type: "quiz_done", count: reviewed + 1 });
  };

  useEffect(() => {
    const h = (e: KeyboardEvent) => {
      if ((e.target as HTMLElement)?.tagName === "TEXTAREA") return;
      const n = "1234".indexOf(e.key);
      if (phase === "ask" && mode === "choice" && n >= 0) choose(n);
      else if (phase === "reveal" && n >= 0) setPick(RATINGS[n][1]);
      else if (phase === "reveal" && e.key === "Enter" && pick) confirm(pick);
    };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  });

  const optionClass = (i: number) => {
    if (!choices) return "ghost";
    if (phase === "reveal" && i === choices.answer) return "opt right";
    if (wrong.includes(i)) return "opt wrong";
    return "opt ghost";
  };

  return (
    <>
      {!card ? <div className="panel">No cards due. Come back tomorrow ✨</div> : (
        <div className="panel quiz">
          <div className="quiz-head">
            <span className="muted">{cards.length} due{card.id.startsWith("jku-") ? " · from the JKU Studienhandbuch" : ` · ${card.concept_id}`}</span>
            <span className="tabs">
              <button className={mode === "choice" ? "" : "ghost"} onClick={() => setMode("choice")}>Multiple choice</button>
              <button className={mode === "typed" ? "" : "ghost"} onClick={() => setMode("typed")}>Type answer</button>
            </span>
          </div>
          <h3>{card.front}</h3>

          {mode === "choice" && (
            !choices ? <p className="muted">Einstein is preparing the options…</p> : (
              <div className="quiz-options">
                {choices.options.map((o, i) => (
                  <button key={i} className={optionClass(i)} disabled={phase === "reveal" || wrong.includes(i)} onClick={() => choose(i)}>
                    <span className="key">{i + 1}</span> {o}
                  </button>
                ))}
                {phase === "ask" && (
                  <p className="muted small">
                    {wrong.length ? "Not quite. One more try." : "Pick one (keys 1–4)."}{" "}
                    <button className="ghost" onClick={() => reveal(1, null)}>I don't know</button>
                  </p>
                )}
              </div>
            )
          )}

          {mode === "typed" && phase !== "reveal" && (
            <>
              <textarea ref={box} rows={4} placeholder="Your answer… (Ctrl+Enter to submit)" value={answer}
                onChange={(e) => setAnswer(e.target.value)} disabled={phase === "grading"}
                onKeyDown={(e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey) && answer.trim()) submitTyped(); }} />
              <p>
                <button disabled={!answer.trim() || phase === "grading"} onClick={submitTyped}>
                  {phase === "grading" ? "Einstein is reading…" : "Submit"}
                </button>{" "}
                <button className="ghost" disabled={phase === "grading"} onClick={() => reveal(1, null)}>I don't know</button>
              </p>
            </>
          )}

          {phase === "reveal" && (
            <>
              {mode === "typed" ? (
                <div className="quiz-compare">
                  <div><span className="muted small">Your answer</span><p>{answer || <i className="muted">(no answer)</i>}</p></div>
                  <div><span className="muted small">Answer</span><p>{card.back}</p></div>
                </div>
              ) : (
                <div className="quiz-explain"><span className="muted small">Explanation</span><p>{card.back}</p></div>
              )}
              {verdict?.why && (
                <p className="quiz-verdict">
                  <b>Einstein:</b> {verdict.why}
                  {mode === "typed" && verdict.by === "keywords" && <span className="muted small"> · rough guess, adjust if it's off</span>}
                </p>
              )}
              <p className="muted small">{pick ? "Rating is selected. Change it if you disagree; Enter confirms." : "How well did you know it?"}</p>
              <p>
                {RATINGS.map(([label, q, key]) => (
                  <button key={label} className={pick === q ? "" : "ghost"} style={{ marginRight: 8 }}
                    onClick={() => (pick === q ? confirm(q) : setPick(q))} title={`key ${key}`}>{label}</button>
                ))}
                <button disabled={!pick} onClick={() => pick && confirm(pick)}>Next →</button>
              </p>
            </>
          )}
        </div>
      )}
      <Mentor screen="quiz" navigate={navigate} event={event} />
    </>
  );
}

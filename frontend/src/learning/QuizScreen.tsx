// Owner: B. Daily SM-2 quiz; the Grandmaster reacts when the day's cards are done.
import { useEffect, useState } from "react";
import { api } from "../shared/api";
import type { Card } from "../shared/types";
import type { ScreenProps } from "../shared/screen";
import Mentor from "./Mentor";
import type { MentorEvent } from "./mentor";

export default function QuizScreen({ navigate }: ScreenProps) {
  const [cards, setCards] = useState<Card[]>([]);
  const [flipped, setFlipped] = useState(false);
  const [reviewed, setReviewed] = useState(0);
  const [event, setEvent] = useState<MentorEvent | null>(null);
  useEffect(() => { api.quizToday().then(setCards); }, []);
  const card = cards[0];
  const rate = async (q: number) => {
    await api.quizReview(card.id, q);
    setFlipped(false);
    const rest = cards.slice(1);
    setCards(rest);
    setReviewed(reviewed + 1);
    if (!rest.length) setEvent({ type: "quiz_done", count: reviewed + 1 });
  };
  return (
    <>
      {!card ? <div className="panel">No cards due. Come back tomorrow ✨</div> : (
        <div className="panel">
          <p className="muted">{cards.length} due · {card.concept_id}</p>
          <h3>{card.front}</h3>
          {flipped ? (
            <>
              <p>{card.back}</p>
              {[["Again", 1], ["Hard", 3], ["Good", 4], ["Easy", 5]].map(([l, q]) => (
                <button key={l} style={{ marginRight: 8 }} onClick={() => rate(q as number)}>{l}</button>
              ))}
            </>
          ) : <button onClick={() => setFlipped(true)}>Show answer</button>}
        </div>
      )}
      <Mentor screen="quiz" navigate={navigate} event={event} />
    </>
  );
}

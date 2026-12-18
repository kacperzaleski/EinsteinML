// Owner: B. Daily SM-2 quiz.
import { useEffect, useState } from "react";
import { api } from "../shared/api";
import type { Card } from "../shared/types";
import type { ScreenProps } from "../shared/screen";

export default function QuizScreen(_: ScreenProps) {
  const [cards, setCards] = useState<Card[]>([]);
  const [flipped, setFlipped] = useState(false);
  useEffect(() => { api.quizToday().then(setCards); }, []);
  const card = cards[0];
  if (!card) return <div className="panel">No cards due. Come back tomorrow ✨</div>;
  const rate = async (q: number) => { await api.quizReview(card.id, q); setFlipped(false); setCards(cards.slice(1)); };
  return (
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
  );
}

// Owner: B. Typed-answer grading for the daily quiz (B-only endpoint, so it lives here, not in shared/).
export type Quality = 1 | 3 | 4 | 5;
export interface QuizGrade { quality: Quality; why: string; by: "llm" | "keywords" }

export async function gradeAnswer(cardId: string, answer: string): Promise<QuizGrade> {
  const r = await fetch(`/api/quiz/${cardId}/grade`, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ answer }),
  });
  if (!r.ok) throw new Error(`${r.status} ${await r.text()}`);
  return r.json();
}

export interface Choices { card_id: string; options: string[]; answer: number; by: "llm" | "demo" | "borrowed" }

export async function getChoices(cardId: string): Promise<Choices> {
  const r = await fetch(`/api/quiz/${cardId}/choices`);
  if (!r.ok) throw new Error(`${r.status} ${await r.text()}`);
  return r.json();
}

/** Multiple choice -> SM-2 quality: right first try = Good, right on the 2nd try = Hard, else Again. */
export const mcQuality = (wrongPicks: number, correct: boolean): Quality => (!correct ? 1 : wrongPicks === 0 ? 4 : 3);
export const MC_MAX_WRONG = 2; // after 2 wrong picks the answer is revealed

export type QuizMode = "choice" | "typed";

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

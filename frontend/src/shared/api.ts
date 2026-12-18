// Joint. Thin typed fetch helpers; add new endpoints here (additive only).
import type * as T from "./types";

async function req<R>(path: string, init?: RequestInit): Promise<R> {
  const r = await fetch(`/api${path}`, { headers: { "Content-Type": "application/json" }, ...init });
  if (!r.ok) throw new Error(`${r.status} ${await r.text()}`);
  return r.json();
}
const post = <R>(path: string, body: unknown) => req<R>(path, { method: "POST", body: JSON.stringify(body) });

export const api = {
  health: () => req<{ ok: boolean; llm: boolean; model: string }>("/health"),
  // knowledge (A)
  courses: () => req<T.Course[]>("/courses"),
  graphView: () => req<T.GraphView>("/graph/view"),
  // learning (B)
  tutor: (body: T.TutorRequest) => post<T.TutorReply>("/tutor", body),
  interviewQuestion: (conceptId: string) => req<T.InterviewQuestion>(`/interview/${conceptId}`),
  interviewJudge: (body: T.InterviewAnswer) => post<T.InterviewResult>("/interview/judge", body),
  quizToday: () => req<T.Card[]>("/quiz/today"),
  quizReview: (cardId: string, quality: number) => post<T.Card>(`/quiz/${cardId}/review`, { quality }),
};

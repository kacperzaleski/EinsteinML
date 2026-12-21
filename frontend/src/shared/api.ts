// Joint. Thin typed fetch helpers; add new endpoints here (additive only).
import type * as T from "./types";

async function req<R>(path: string, init?: RequestInit): Promise<R> {
  const r = await fetch(`/api${path}`, { headers: { "Content-Type": "application/json" }, ...init });
  if (!r.ok) throw new Error(`${r.status} ${await r.text()}`);
  return r.json();
}
const post = <R>(path: string, body: unknown) => req<R>(path, { method: "POST", body: JSON.stringify(body) });

export const api = {
  health: () => req<{ ok: boolean; llm: boolean; model: string | null }>("/health"),
  // knowledge (A)
  courses: () => req<T.Course[]>("/courses"),
  graphView: () => req<T.GraphView>("/graph/view"),
  moodleSync: () => req<{ connected_as: string; imported_courses: number; imported_assignments: number; courses: T.Course[]; notice: string }>("/moodle/sync", { method: "POST" }),
  // learning (B)
  tutor: (body: T.TutorRequest) => post<T.TutorReply>("/tutor", body),
  gameAgent: (body: T.AgentRequest) => post<T.AgentReply>("/agent", body),
  interviewQuestion: (conceptId: string) => req<T.InterviewQuestion>(`/interview/${encodeURIComponent(conceptId)}`),
  interviewJudge: (body: T.InterviewAnswer) => post<T.InterviewResult>("/interview/judge", body),
  quizToday: () => req<T.Card[]>("/quiz/today"),
  quizReview: (cardId: string, quality: number) => post<T.Card>(`/quiz/${cardId}/review`, { quality }),
  // personalization + side quests (joint)
  studyProfile: () => req<T.StudyProfile>("/study-profile"),
  setStudyProfile: (body: T.StudyProfile) => req<T.StudyProfile>("/study-profile", { method: "PUT", body: JSON.stringify(body) }),
  quests: () => req<T.Quest[]>("/quests"),
  createQuest: (body: T.QuestRequest) => post<T.Quest>("/quests", body),
  deleteQuest: (id: string) => req<{ ok: boolean }>(`/quests/${id}`, { method: "DELETE" }),
};

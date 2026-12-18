// Owner: B. Mirror of backend/app/learning/mentor.py.
export type Mood = "idle" | "happy" | "proud" | "worried" | "wise";
export interface MentorAction { label: string; screen: string; concept_id: string | null; assignment_id: string | null }
export interface MentorLine { mood: Mood; text: string; actions: MentorAction[] }
export interface MentorEvent {
  type: "interview_result" | "quiz_done"; concept_id?: string; score?: number; missing?: string[]; count?: number;
}
export interface MentorReply { name: string; lines: MentorLine[] }

export async function askMentor(screen: string, opts: { event?: MentorEvent; ask?: boolean } = {}): Promise<MentorReply> {
  const r = await fetch("/api/mentor", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ screen, hour: new Date().getHours(), ...opts }),
  });
  if (!r.ok) throw new Error(`${r.status}`);
  return r.json();
}

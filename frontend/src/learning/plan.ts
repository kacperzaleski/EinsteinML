// Owner: B. Types + fetch helpers for /api/plan* (mirror of backend/app/learning/planner.py).

export interface PlanSettings { daily_minutes: number; buffer_days: number; max_new_concepts: number; study_weekdays: number[] }
export interface PlanItem { kind: "review" | "learn" | "work"; title: string; minutes: number; assignment_id: string | null; concept_id: string | null }
export interface PlanDay { date: string; capacity: number; load: number; items: PlanItem[] }
export type AssignmentStatus = "on_track" | "uses_buffer" | "at_risk" | "done";
export interface AssignmentPlan {
  id: string; title: string; course_id: string; due: string; target: string; remaining_minutes: number;
  learn_concepts: string[]; finish: string | null; status: AssignmentStatus; days_left: number;
}
export interface Rescue { daily_minutes: number; max_new_concepts: number; possible: boolean }
export interface Plan { today: string; settings: PlanSettings; days: PlanDay[]; assignments: AssignmentPlan[]; warnings: string[]; rescue: Rescue | null }
export interface AssignmentProgress { done: boolean; estimate_minutes: number; spent_minutes: number }

export const STATUS: Record<AssignmentStatus, { label: string; color: string }> = {
  on_track: { label: "On track", color: "var(--good)" },
  uses_buffer: { label: "Eats buffer", color: "var(--warn)" },
  at_risk: { label: "At risk", color: "var(--gap)" },
  done: { label: "Done", color: "var(--muted)" },
};

async function req<R>(path: string, init?: RequestInit): Promise<R> {
  const r = await fetch(`/api${path}`, { headers: { "Content-Type": "application/json" }, ...init });
  if (!r.ok) throw new Error(`${r.status} ${await r.text()}`);
  return r.json();
}

export const planApi = {
  plan: () => req<Plan>("/plan"),
  saveSettings: (s: PlanSettings) => req<PlanSettings>("/plan/settings", { method: "PUT", body: JSON.stringify(s) }),
  updateAssignment: (id: string, u: Partial<AssignmentProgress> & { add_minutes?: number }) =>
    req<AssignmentProgress>(`/plan/assignments/${id}`, { method: "PUT", body: JSON.stringify(u) }),
};

export const fmtMin = (m: number) => (m >= 60 ? `${Math.floor(m / 60)}h${m % 60 ? ` ${m % 60}m` : ""}` : `${m}m`);

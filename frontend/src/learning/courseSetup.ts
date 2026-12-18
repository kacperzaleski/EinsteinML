// Owner: B. Thin helpers for the review-first course setup flow.
import type { Assignment, Course, GraphView } from "../shared/types";

async function json<R>(path: string, init?: RequestInit): Promise<R> {
  const response = await fetch(`/api${path}`, init);
  if (!response.ok) throw new Error(`${response.status} ${await response.text()}`);
  return response.json();
}

export async function previewCourse(file: File | null, semester: string, url: string): Promise<Course> {
  const body = new FormData();
  body.set("semester", semester);
  if (file) body.set("file", file);
  if (url.trim()) body.set("url", url.trim());
  return json<Course>("/ingest/preview", { method: "POST", body });
}

export function confirmCourse(course: Course): Promise<Course> {
  return json<Course>("/ingest/confirm", {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(course),
  });
}

export async function generateStarterCards(conceptId: string): Promise<number> {
  const result = await json<{ cards: unknown[] }>("/cards/generate", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ concept_id: conceptId, count: 4 }),
  });
  return result.cards.length;
}

export async function loadPlanSummary(): Promise<{ assignments: number; scheduledToday: number }> {
  const plan = await json<{ assignments: unknown[]; days: { items: unknown[] }[] }>("/plan");
  return { assignments: plan.assignments.length, scheduledToday: plan.days[0]?.items.length ?? 0 };
}

export async function loadConcepts(): Promise<GraphView["graph"]["concepts"]> {
  const response = await json<GraphView>("/graph/view");
  return response.graph.concepts;
}

export function emptyAssignment(courseId: string, index: number): Assignment {
  return {
    id: `${courseId}-assignment-${Date.now()}-${index + 1}`, course_id: courseId, title: "New assignment", description: "",
    concept_ids: [], due: null, source_url: null,
  };
}

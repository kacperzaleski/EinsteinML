// Mirror of backend/app/shared/schemas.py. Change both in the same `contract:` commit.

export interface Concept { id: string; name: string; domain: string; description: string; year?: number | null }
export interface Edge { prereq: string; concept: string }
export interface Graph { concepts: Concept[]; edges: Edge[] }

export interface Assignment {
  id: string; course_id: string; title: string; description: string;
  concept_ids: string[]; due: string | null; source_url: string | null;
}
export interface Course {
  id: string; title: string; semester: string; description: string;
  concept_ids: string[]; assignments: Assignment[]; source_url: string | null;
}

export type ConceptState = "mastered" | "learning" | "in_course" | "gap" | "unknown";
export interface ConceptStatus { concept_id: string; state: ConceptState; mastery: number | null; needed_for: string[] }
export interface GraphView { graph: Graph; statuses: ConceptStatus[] }

export interface MasteryEvent { concept_id: string; score: number; source: "quiz" | "interview" | "tutor" | "manual"; at?: string }
export interface ChatMessage { role: "user" | "assistant"; content: string }
export interface TutorRequest { assignment_id: string; message: string; history: ChatMessage[]; mode: "teach" | "hint" | "solution" }
export interface TutorReply { reply: string }
export interface AgentRequest {
  screen: string; question: string; history: ChatMessage[];
  concept_id?: string; assignment_id?: string;
}
export interface AgentReply { reply: string; live: boolean }

export interface InterviewQuestion { concept_id: string; question: string }
export interface InterviewAnswer { concept_id: string; question: string; explanation: string }
export interface Rubric { correctness: number; completeness: number; clarity: number; terminology: number }
export interface InterviewResult { concept_id: string; score: number; rubric: Rubric; feedback: string; missing_concepts: string[] }

export interface Card { id: string; concept_id: string; front: string; back: string; ease: number; interval_days: number; reps: number; due: string }

export type StudyLevel = "bachelor" | "master";
export interface StudyProfile { level: StudyLevel; interests: string[] }
export interface Resource { kind: "paper" | "video" | "article"; title: string; url: string; source: string; why: string; year: number | null }
export interface QuestStep { concept_id: string; title: string; summary: string; resources: Resource[]; checkpoint: string }
export interface QuestRequest { goal: string; from_concept?: string | null }
export interface Quest {
  id: string; title: string; goal: string; from_concept: string | null; level: StudyLevel;
  steps: QuestStep[]; new_concepts: Concept[]; new_edges: Edge[]; mock: boolean; created: string;
}

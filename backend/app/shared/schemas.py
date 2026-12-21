"""THE CONTRACT. Source of truth for data shared between role A and role B.

Additive changes only (new optional fields / new models), committed alone with prefix `contract:`.
Mirror every change in frontend/src/shared/types.ts in the same commit.
"""
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

# ---------- Knowledge (A produces, B consumes) ----------

class Concept(BaseModel):
    id: str  # JKU course id ("<module id>/<course>"; contains slashes) or a side-quest slug
    name: str
    domain: str  # curriculum module id, e.g. "ai-msc/machine-learning-and-perception", or "side-quest"
    description: str = ""
    year: int | None = None  # recommended curriculum year: 1-3 bachelor, 4-5 master


class Edge(BaseModel):
    prereq: str  # concept id that must be known first
    concept: str  # concept id that builds on it


class Graph(BaseModel):
    concepts: list[Concept]
    edges: list[Edge]


class Assignment(BaseModel):
    id: str
    course_id: str
    title: str
    description: str
    concept_ids: list[str] = []
    due: date | None = None
    source_url: str | None = None


class Course(BaseModel):
    id: str
    title: str
    semester: str
    description: str = ""
    concept_ids: list[str] = []
    assignments: list[Assignment] = []
    source_url: str | None = None


ConceptState = Literal["mastered", "learning", "in_course", "gap", "unknown"]


class ConceptStatus(BaseModel):
    concept_id: str
    state: ConceptState
    mastery: float | None = None  # 0..1, None = never assessed
    needed_for: list[str] = []  # for gaps: concept ids in the user's courses that depend on it


class GraphView(BaseModel):
    graph: Graph
    statuses: list[ConceptStatus]


# ---------- Learning (B produces, A consumes) ----------

class MasteryEvent(BaseModel):
    concept_id: str
    score: float = Field(ge=0, le=1)
    source: Literal["quiz", "interview", "tutor", "manual"]
    at: datetime = Field(default_factory=datetime.now)


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class TutorRequest(BaseModel):
    assignment_id: str
    message: str
    history: list[ChatMessage] = []
    mode: Literal["teach", "hint", "solution"] = "teach"


class TutorReply(BaseModel):
    reply: str


class AgentRequest(BaseModel):
    screen: str
    question: str = Field(min_length=1, max_length=2000)
    history: list[ChatMessage] = Field(default_factory=list, max_length=12)
    concept_id: str | None = None
    assignment_id: str | None = None


class AgentReply(BaseModel):
    reply: str
    live: bool = True


class InterviewQuestion(BaseModel):
    concept_id: str
    question: str


class InterviewAnswer(BaseModel):
    concept_id: str
    question: str
    explanation: str  # what the user said / typed


class Rubric(BaseModel):
    correctness: int = Field(ge=0, le=5)
    completeness: int = Field(ge=0, le=5)
    clarity: int = Field(ge=0, le=5)
    terminology: int = Field(ge=0, le=5)


class InterviewResult(BaseModel):
    concept_id: str
    score: float = Field(ge=0, le=1)
    rubric: Rubric
    feedback: str
    missing_concepts: list[str] = []  # concept ids, feeds gaps in the graph


class Card(BaseModel):
    id: str
    concept_id: str
    front: str
    back: str
    ease: float = 2.5
    interval_days: int = 0
    reps: int = 0
    due: date = Field(default_factory=date.today)


class Review(BaseModel):
    quality: int = Field(ge=0, le=5)  # SM-2: 0 blackout .. 5 perfect


# ---------- Personalization + side quests (joint) ----------

StudyLevel = Literal["bachelor", "master"]


class StudyProfile(BaseModel):
    level: StudyLevel = "bachelor"  # bachelor: intuition first, simple; master: formal, papers, depth
    interests: list[str] = []  # free-text topics the student wants to explore


class Resource(BaseModel):
    kind: Literal["paper", "video", "article"]
    title: str
    url: str  # always taken from a search result, never written by the model
    source: str  # arxiv | semantic-scholar | youtube | web
    why: str = ""
    year: int | None = None


class QuestStep(BaseModel):
    concept_id: str  # a graph concept id, or one of Quest.new_concepts
    title: str
    summary: str  # what to learn here, pitched at the student's level
    resources: list[Resource] = []
    checkpoint: str = ""  # interview question that proves the step


class QuestRequest(BaseModel):
    goal: str  # e.g. "after the XAI lecture I want to go deeper, toward AI safety"
    from_concept: str | None = None


class Quest(BaseModel):
    """A side quest an agent designed for one student: a new branch hanging off the graph."""
    id: str
    title: str
    goal: str
    from_concept: str | None = None
    level: StudyLevel = "bachelor"
    steps: list[QuestStep] = []
    new_concepts: list[Concept] = []  # join this student's graph, domain "side-quest"
    new_edges: list[Edge] = []
    mock: bool = False  # True when built without an LLM (fixture quest)
    created: datetime = Field(default_factory=datetime.now)

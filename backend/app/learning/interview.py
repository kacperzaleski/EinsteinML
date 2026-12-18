"""Interview mode: ask the user to explain a concept, judge it with a rubric. Owner: B."""
from pydantic import BaseModel

from app.knowledge.graph import get_graph
from app.shared import llm
from app.shared.schemas import InterviewAnswer, InterviewQuestion, InterviewResult, Rubric

JUDGE_SYSTEM = """You are a strict but fair ML interviewer grading a student's spoken explanation.
Score each rubric dimension 0-5: correctness, completeness, clarity, terminology.
score = overall 0..1. feedback = 2-4 sentences, concrete, addressed to the student.
missing_concepts = ids of prerequisite or related concepts the explanation shows they don't understand,
chosen ONLY from this list: {ids}"""


class _Q(BaseModel):
    question: str


def question(concept_id: str) -> InterviewQuestion:
    name = next((c.name for c in get_graph().concepts if c.id == concept_id), concept_id)
    if not llm.available():
        return InterviewQuestion(concept_id=concept_id, question=f"Explain {name} as if to a fellow student.")
    q = llm.structured(
        system="You are an ML interviewer. Ask one open question that makes the candidate explain, not recite.",
        prompt=f"Concept: {name}", schema=_Q, effort="low",
    )
    return InterviewQuestion(concept_id=concept_id, question=q.question)


def judge(ans: InterviewAnswer) -> InterviewResult:
    ids = ", ".join(c.id for c in get_graph().concepts)
    if not llm.available():
        return InterviewResult(concept_id=ans.concept_id, score=0.5,
                               rubric=Rubric(correctness=3, completeness=2, clarity=3, terminology=2),
                               feedback="(mock: no LLM credentials) Decent start; go deeper on the math.",
                               missing_concepts=[])
    res = llm.structured(
        system=JUDGE_SYSTEM.format(ids=ids),
        prompt=f"Concept: {ans.concept_id}\nQuestion: {ans.question}\nStudent's explanation:\n{ans.explanation}",
        schema=InterviewResult,
    )
    res.concept_id = ans.concept_id
    return res

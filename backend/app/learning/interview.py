"""Interview mode: ask the user to explain a concept, judge it with a rubric. Owner: B."""
from pydantic import BaseModel

from app.knowledge.graph import get_graph
from app.learning import persona
from app.shared import llm
from app.shared.schemas import InterviewAnswer, InterviewQuestion, InterviewResult, Rubric

JUDGE_TASK = """Grade the apprentice's spoken explanation of one concept.
Score each rubric dimension 0-5: correctness, completeness, clarity, terminology.
score = overall 0..1. feedback = 2-4 sentences, concrete, addressed to the apprentice in your voice.
missing_concepts = ids of prerequisite or related concepts the explanation shows they don't understand,
chosen ONLY from this list: {ids}"""


class _Q(BaseModel):
    question: str


def question(concept_id: str) -> InterviewQuestion:
    name = next((c.name for c in get_graph().concepts if c.id == concept_id), concept_id)
    if not llm.available():
        return InterviewQuestion(concept_id=concept_id, question=f"Tell me, apprentice: how would you explain {name} to a fellow traveller who has never heard of it?")
    q = llm.structured(
        system=persona.system_prompt("interviewer", "Ask ONE open question about the concept that makes the apprentice "
                                     "explain how and why it works. One or two sentences."),
        prompt=f"Concept: {name}", schema=_Q, effort="low",
    )
    return InterviewQuestion(concept_id=concept_id, question=q.question)


def judge(ans: InterviewAnswer) -> InterviewResult:
    ids = ", ".join(c.id for c in get_graph().concepts)
    if not llm.available():
        return InterviewResult(concept_id=ans.concept_id, score=0.5,
                               rubric=Rubric(correctness=3, completeness=2, clarity=3, terminology=2),
                               feedback="(mock: no LLM credentials) A fair start, apprentice. The shape is right; now show me the math beneath it.",
                               missing_concepts=[])
    res = llm.structured(
        system=persona.system_prompt("judge", JUDGE_TASK.format(ids=ids)),
        prompt=f"Concept: {ans.concept_id}\nQuestion: {ans.question}\nStudent's explanation:\n{ans.explanation}",
        schema=InterviewResult,
    )
    res.concept_id = ans.concept_id
    return res

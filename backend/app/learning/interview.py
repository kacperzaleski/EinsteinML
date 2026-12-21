"""Interview mode: ask the user to explain a concept, judge it with a rubric. Owner: B.

Concepts are JKU courses: questions and grading are grounded in the course's published learning outcomes.
"""
import random

from pydantic import BaseModel

from app.knowledge.graph import get_graph
from app.learning import jku, persona
from app.shared import llm
from app.shared.schemas import InterviewAnswer, InterviewQuestion, InterviewResult, Rubric

JUDGE_TASK = """Grade the apprentice's explanation of one concept using the same evidence standard every time.

Score each rubric dimension from 0 to 5 using these anchors:
0 = no relevant understanding shown, or answer is absent.
1 = mostly incorrect; isolated relevant words do not count as understanding.
2 = some correct pieces, but a major misconception or missing core idea remains.
3 = basically correct explanation of the central idea, with limited detail or a small omission.
4 = correct, clear explanation with useful detail; only a minor omission or imprecision.
5 = accurate, complete for the question, and precise, including important assumptions or nuance.

Judge the substance, not answer length, confidence, writing polish, or use of Einstein's voice. A short answer can earn 5
when it fully answers the question. Use the same anchors for every concept and study level.
Set score to the arithmetic mean of the four rubric dimensions divided by 5 (a value from 0 to 1).
feedback = 2-4 concrete sentences addressed to the apprentice in your voice; explain the strongest point and the main next step.
missing_concepts = prerequisite or related concept ids the explanation shows they don't understand, chosen ONLY from this list: {ids}."""


class _Q(BaseModel):
    question: str


def question(concept_id: str) -> InterviewQuestion:
    name = next((c.name for c in get_graph().concepts if c.id == concept_id), concept_id)
    outcomes = [s for s in (jku.course(concept_id) or {"skills": []})["skills"] if s["text"]]
    if outcomes:
        s = random.choice(outcomes)
        offline = InterviewQuestion(concept_id=concept_id, question=f"{name}, apprentice. The Studienhandbuch promises: "
                                    f"“{s['text']}” Show me: explain it in your own words, with an example.")
    else:
        offline = InterviewQuestion(concept_id=concept_id, question=f"Tell me, apprentice: how would you explain {name} to a fellow traveller who has never heard of it?")
    if not llm.available():
        return offline
    try:
        q = llm.structured(
            system=persona.system_prompt("interviewer", "Ask ONE open question about the concept that makes the apprentice "
                                         "explain how and why it works. One or two sentences. If learning outcomes "
                                         "are given, pick one of them and stay within it."),
            prompt=f"Concept: {name}\n{jku.brief(concept_id)}", schema=_Q, effort="low", max_tokens=1500,  # reasoning models think inside this budget
        )
    except llm.LLMUnavailable:
        return offline
    return InterviewQuestion(concept_id=concept_id, question=q.question)


def judge(ans: InterviewAnswer) -> InterviewResult:
    ids = ", ".join(jku.related(ans.concept_id) or [c.id for c in get_graph().concepts])
    if not llm.available():
        return InterviewResult(concept_id=ans.concept_id, score=0.5,
                               rubric=Rubric(correctness=3, completeness=2, clarity=3, terminology=2),
                               feedback="(mock: no LLM credentials) A fair start, apprentice. The shape is right; now show me the math beneath it.",
                               missing_concepts=[])
    res = llm.structured(
        system=persona.system_prompt("judge", JUDGE_TASK.format(ids=ids)),
        prompt=f"Concept: {ans.concept_id}\n{jku.brief(ans.concept_id)}\nQuestion: {ans.question}\nStudent's explanation:\n{ans.explanation}",
        schema=InterviewResult,
    )
    res.concept_id = ans.concept_id
    # Keep the displayed overall score consistent with the rubric even if the model's
    # independently generated score drifts from its dimension ratings.
    res.score = sum((res.rubric.correctness, res.rubric.completeness,
                     res.rubric.clarity, res.rubric.terminology)) / 20
    return res

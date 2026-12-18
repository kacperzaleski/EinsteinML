"""Study-level personalization (joint): the student's StudyProfile and the prompt note each AI role adds.

bachelor: intuition first, simple language, analogies. master: formal, derivations, papers, depth.
"""
from app.shared import store
from app.shared.schemas import StudyProfile

_TEACH = {
    "bachelor": ("The student is a bachelor student. Start with the intuition and an everyday analogy, then one "
                 "small worked example, then the formal statement. Bring in notation only once the idea is clear, "
                 "and define every term the first time you use it. Keep paragraphs short."),
    "master": ("The student is a master student. Be precise and formal: definitions, assumptions, derivations, and "
               "where results come from (name the key papers). Skip basic analogies unless asked. Point out "
               "open questions and good directions to go deeper."),
}
_JUDGE = {
    "bachelor": ("Grade at bachelor level: correct key ideas and sound intuition earn full marks; "
                 "formal derivations are not required."),
    "master": "Grade at master level: expect correct terminology, the underlying math and its assumptions.",
}


def get() -> StudyProfile:
    return StudyProfile(**store.load("study_profile", {}))


def save(p: StudyProfile) -> StudyProfile:
    store.save("study_profile", p)
    return p


def style_note(role: str = "tutor") -> str:
    """One paragraph to append to a system prompt. role "judge" gets grading expectations instead."""
    level = get().level
    return (_JUDGE if role == "judge" else _TEACH)[level]

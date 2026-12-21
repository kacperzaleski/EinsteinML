import pytest

from app import mcp_server as m
from app.shared import llm


@pytest.fixture(autouse=True)
def no_llm(monkeypatch):
    monkeypatch.setattr(llm, "available", lambda provider=None: False)
    monkeypatch.setattr(llm, "_resolve", lambda p: (_ for _ in ()).throw(llm.LLMUnavailable("x")))


def test_tools_are_registered():
    import asyncio
    names = {t.name for t in asyncio.run(m.server.list_tools())}
    assert {"skill_tree", "explore_concept", "design_side_quest", "list_side_quests", "quiz_due", "quiz_answer",
            "set_study_level"} <= names


def test_skill_tree_and_explore():
    assert "Gaps" in m.skill_tree()
    out = m.explore_concept("Mathematics for AI II")
    assert "Behind it" in out and "Mathematics for AI I " in out
    assert "No concept matches" in m.explore_concept("quantum gravity")


def test_side_quest_lands_in_the_game():
    out = m.design_side_quest("XAI to AI safety", "ai-bsc/machine-learning-and-perception/machine-learning-supervised-techniques")
    assert "example quest" in out and "arxiv.org" in out
    assert "From explainable AI" in m.list_side_quests()
    assert "AI Safety" in m.explore_concept("ai-safety")


def test_quiz_round_trip():
    due = m.quiz_due(1)
    card_id = due.split()[1]
    assert "A)" in due and "D)" in due
    from app.learning import routes
    ans = routes.quiz_card_choices(card_id).answer
    wrong = "ABCD"[(ans + 1) % 4]
    assert "try once more" in m.quiz_answer(card_id, wrong)
    assert m.quiz_answer(card_id, "ABCD"[ans], attempt=2).startswith("Correct")
    assert card_id not in m.quiz_due(20)  # reviewed: not due today any more


def test_study_level():
    assert m.set_study_level("master") == "Study level set to master."
    assert "must be" in m.set_study_level("phd")

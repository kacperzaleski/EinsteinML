"""Generate and persist study cards. Owner: B."""
import logging
import uuid
from datetime import date

from pydantic import BaseModel, Field, model_validator

from app.learning import persona
from app.shared import llm, store
from app.shared.schemas import Assignment, Card, Concept

log = logging.getLogger(__name__)


class GenerateRequest(BaseModel):
    concept_id: str | None = None
    assignment_id: str | None = None
    count: int = Field(default=4, ge=3, le=5)

    @model_validator(mode="after")
    def one_source(self):
        if bool(self.concept_id) == bool(self.assignment_id):
            raise ValueError("provide exactly one of concept_id or assignment_id")
        return self


class DraftCard(BaseModel):
    front: str = Field(min_length=5, max_length=400)
    back: str = Field(min_length=5, max_length=1200)


class DraftBatch(BaseModel):
    cards: list[DraftCard]


class GeneratedCards(BaseModel):
    cards: list[Card]
    source: str


def _mock_drafts(title: str, description: str, count: int) -> list[DraftCard]:
    """Useful, honest offline prompts grounded in the course/ontology description."""
    title = title.strip()[:300] or "this topic"
    context = description.strip()[:900] or f"{title} is a topic in the course. Explain it using your course notes."
    drafts = [
        DraftCard(front=f"Explain {title} in your own words.", back=context),
        DraftCard(front=f"What is the main idea or purpose of {title}?", back=context),
        DraftCard(front=f"Give an example that demonstrates {title}.",
                  back=f"Use a concrete example and explain how it illustrates this idea: {context}"),
        DraftCard(front=f"What assumption or limitation should you check when using {title}?",
                  back=f"Use the assumptions and limitations from your course material. Starting point: {context}"),
        DraftCard(front=f"How does {title} connect to the surrounding material?",
                  back=f"Explain the connection using the key idea: {context}"),
    ]
    return drafts[:count]


def _draft(title: str, description: str, count: int) -> tuple[list[DraftCard], str]:
    title = title.strip()[:300]
    description = description.strip()[:4000]
    if llm.available("grok"):
        try:
            batch = llm.structured(
                system=persona.system_prompt(
                    "tutor",
                    "Create concise active-recall flashcards. Each card asks one clear question and has a "
                    "self-contained, factually grounded answer. Avoid duplicate questions, trivia, and unsupported claims.",
                ),
                prompt=(f"Create exactly {count} cards.\nTopic: {title}\nSource description:\n{description}\n"
                        "Use the source description as the factual boundary. Make questions useful for retrieval practice."),
                schema=DraftBatch,
                effort="low",
                provider="grok",
            )
            if len(batch.cards) != count:
                raise ValueError(f"expected {count} cards; got {len(batch.cards)}")
            return batch.cards, "llm"
        except Exception as e:
            log.warning("card generation failed (%s); using offline prompts", e)
    return _mock_drafts(title, description, count), "mock"


def generate(title: str, description: str, concept_ids: list[str], count: int = 4) -> tuple[list[Card], str]:
    if not concept_ids:
        raise ValueError("cards need at least one linked concept")
    drafts, source = _draft(title, description, count)
    today = date.today()
    cards = [Card(id=uuid.uuid4().hex[:8], concept_id=concept_ids[i % len(concept_ids)],
                  front=d.front, back=d.back, due=today) for i, d in enumerate(drafts)]
    existing = [Card(**raw) for raw in store.load("cards", [])]
    store.save("cards", existing + cards)
    return cards, source


def for_concept(concept: Concept, count: int = 4) -> tuple[list[Card], str]:
    return generate(concept.name, concept.description, [concept.id], count)


def for_assignment(assignment: Assignment, count: int = 4) -> tuple[list[Card], str]:
    concepts = ", ".join(assignment.concept_ids)
    description = assignment.description
    if concepts:
        description += f"\nRelated course concepts: {concepts}."
    return generate(assignment.title, description, assignment.concept_ids, count)


def ensure_concept_cards(concept: Concept) -> tuple[list[Card], str] | None:
    existing = [Card(**raw) for raw in store.load("cards", [])]
    if any(card.concept_id == concept.id for card in existing):
        return None
    return for_concept(concept)

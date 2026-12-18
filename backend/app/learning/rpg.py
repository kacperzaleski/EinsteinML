"""RPG layer: hero classes, personality quiz, items, XP/levels, stats. Owner: B.

Everything except the chosen character is *derived* from mastery events and the graph, so
progress can never drift out of sync with what the user actually learned.
"""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.knowledge import graph as kgraph
from app.shared import mastery, store
from app.shared.schemas import Graph

Stat = Literal["INT", "WIS", "ARC", "CUN", "VIT", "CRF"]
STATS: list[Stat] = ["INT", "WIS", "ARC", "CUN", "VIT", "CRF"]
STAT_NAMES = {"INT": "Intellect", "WIS": "Wisdom", "ARC": "Arcana", "CUN": "Cunning", "VIT": "Vitality", "CRF": "Craft"}
DOMAIN_STAT: dict[str, Stat] = {
    "math": "INT", "foundations": "WIS", "classical": "WIS", "tools": "CRF", "deep-learning": "ARC",
    "vision": "ARC", "rl": "CUN", "agents": "CUN", "life-science": "VIT", "physical-ai": "CRF",
    "side-quest": "WIS",  # self-chosen paths: curiosity is wisdom
}
Rarity = Literal["common", "uncommon", "rare", "epic", "legendary"]
ItemKind = Literal["weapon", "armor", "trinket", "tome", "potion"]


# ---------- classes ----------

class HeroClass(BaseModel):
    id: str
    name: str
    track: str  # the real-world focus, e.g. "Computer Vision"
    description: str
    focus_domains: list[str]
    main_stat: Stat
    color: str  # hex, used for the hero sprite


CLASSES = [
    HeroClass(id="sage", name="Rune Sage", track="Classical ML & Statistics", main_stat="WIS", color="#f2c14e",
              description="Trusts old, proven runes: regression, trees, kernels. Explains every prediction.",
              focus_domains=["classical", "foundations"]),
    HeroClass(id="neuromancer", name="Neuromancer", track="Deep Learning", main_stat="ARC", color="#b46ef0",
              description="Weaves layers of neurons into ever deeper spells. Lives in the Deep Forest.",
              focus_domains=["deep-learning", "math"]),
    HeroClass(id="seer", name="Seer", track="Computer Vision", main_stat="ARC", color="#4ea8de",
              description="Reads the world through light: pixels, patches and the lenses that bind them to words.",
              focus_domains=["vision", "deep-learning"]),
    HeroClass(id="summoner", name="Summoner", track="LLMs & Agents", main_stat="CUN", color="#e84a5f",
              description="Binds language spirits to tools and plans, and sends them off to act on their own.",
              focus_domains=["agents", "rl"]),
    HeroClass(id="alchemist", name="Alchemist", track="AI for Life Science", main_stat="VIT", color="#5fd068",
              description="Brews models from sequences, cells and molecules. Folds proteins for breakfast.",
              focus_domains=["life-science", "foundations"]),
    HeroClass(id="artificer", name="Artificer", track="Physical AI & Robotics", main_stat="CRF", color="#f78154",
              description="Builds golems that sense, plan and move. Their worst enemy: the sim-to-real gap.",
              focus_domains=["physical-ai", "rl"]),
]
CLASS_BY_ID = {c.id: c for c in CLASSES}
FOCUS_XP_MULT = 1.5


class QuizAnswer(BaseModel):
    text: str
    class_id: str


class PersonalityQuestion(BaseModel):
    question: str
    answers: list[QuizAnswer]


def _q(question: str, **answers: str) -> PersonalityQuestion:
    return PersonalityQuestion(question=question, answers=[QuizAnswer(text=t, class_id=c) for c, t in answers.items()])


PERSONALITY_QUIZ = [
    _q("A dragon blocks the mountain pass. You…",
       sage="Study centuries of dragon records and predict its next move",
       neuromancer="Fight it a thousand times in your head until the pattern clicks",
       seer="Watch it closely: every scale and shadow tells you something",
       summoner="Send three clever helpers to negotiate while you plan",
       alchemist="Brew something from the herbs around you that puts it to sleep",
       artificer="Build a mechanical decoy that lures it away"),
    _q("The kind of problem that keeps you up at night:",
       sage="Messy tables of data that hide one clear, explainable answer",
       neuromancer="Why a giant network learns at all, and how to make it learn faster",
       seer="Getting a machine to truly see a scene",
       summoner="An assistant that can plan and finish a whole task on its own",
       alchemist="Cracking biology: proteins, cells, medicine",
       artificer="Robots that move gracefully in the real, messy world"),
    _q("In an adventuring party you are the one who…",
       sage="Explains why the plan works before anyone moves",
       neuromancer="Goes deepest into the dungeon to find the most powerful artifact",
       seer="Notices the trap nobody else saw",
       summoner="Coordinates everyone and delegates the jobs",
       alchemist="Keeps everyone alive with careful experiments",
       artificer="Fixes the broken cart and turns it into a siege engine"),
]


# ---------- items ----------

class Item(BaseModel):
    id: str
    concept_id: str
    name: str
    kind: ItemKind
    rarity: Rarity
    flavor: str
    stat: Stat


# Hand-made items for well-known concepts; everything else gets a generated one by domain.
CATALOG: dict[str, tuple[str, ItemKind, str]] = {
    "linear-algebra": ("Tome of Matrices", "tome", "Every spell in this land is secretly a matrix multiplication."),
    "calculus": ("Tome of Infinitesimals", "tome", "Change, measured in steps too small to see."),
    "probability": ("Dice of Chance", "trinket", "Fair dice. Probably."),
    "bayesian-inference": ("Tome of Priors", "tome", "Its pages rewrite themselves as evidence arrives."),
    "mle": ("Lens of Likelihood", "trinket", "Shows which story makes the data least surprising."),
    "gradient-descent": ("Boots of Steepest Descent", "armor", "Every step goes downhill. Mind the step size, or you'll overshoot the valley."),
    "regularization": ("Ridge Shield", "armor", "Absorbs overfitting at the price of a little bias."),
    "cross-validation": ("Five-Fold Mirror", "trinket", "Shows you five views, never the one you trained on."),
    "linear-regression": ("Straightedge of Least Squares", "weapon", "Draws the one line that annoys every point the least."),
    "logistic-regression": ("Sigmoid Sling", "weapon", "Squashes any shot into a probability between 0 and 1."),
    "decision-trees": ("Branching Wand", "weapon", "Asks one yes/no question at a time until the truth falls out."),
    "ensembles": ("Staff of the Random Forest", "weapon", "A hundred weak trees, one strong staff."),
    "svm": ("Blade of the Widest Margin", "weapon", "Cuts cleanly, leaving as much room as possible on both sides."),
    "pca": ("Prism of Principal Components", "trinket", "Splits any light into its strongest directions."),
    "clustering": ("k Lodestones", "trinket", "k stones that pull the scattered toward their centers."),
    "backpropagation": ("Chain-Rule Gauntlets", "armor", "Pass the blame backward, link by link."),
    "cnn": ("Kernel Lantern", "trinket", "Slides its small light across every patch of the dark."),
    "rnn": ("Looping Hourglass", "trinket", "Remembers everything… until the gradient fades."),
    "embeddings": ("Atlas of Hidden Space", "tome", "Things that mean alike sit close together on its pages."),
    "attention": ("Amulet of Attention", "trinket", "Lets its wearer look at everything at once and weigh what matters."),
    "transformers": ("Crown of Many Heads", "armor", "Eight heads are better than one."),
    "gans": ("Twin Masks of Forger and Critic", "armor", "Two masks locked in an endless duel; both get better."),
    "vae": ("Cauldron of Latent Brews", "trinket", "Pour in a face, stir the latent soup, ladle out a new one."),
    "diffusion": ("Mist Staff", "weapon", "Summons images out of pure noise, one patient step at a time."),
    "mdp": ("Map of States and Rewards", "tome", "Every crossroads marked with what it pays."),
    "q-learning": ("Q-Table Codex", "tome", "Lists the worth of every move in every place. Very, very long."),
    "policy-gradient": ("Gambler's Dice", "trinket", "Roll, see the reward, nudge the odds. Repeat."),
    "language-models": ("Oracle's Quill", "weapon", "Writes the next word. Then the next."),
    "rag": ("Key to the Endless Library", "trinket", "Fetches the right scroll before you speak."),
    "rlhf": ("Feather of Human Preference", "trinket", "Tickles the oracle toward answers people like."),
    "tool-use-agents": ("Summoning Circle", "trinket", "Binds a spirit to hammers, maps and calculators."),
    "multi-agent-systems": ("Banner of the Many", "armor", "A whole party of spirits, one banner."),
    "clip": ("Twin-Sight Spectacles", "trinket", "See a picture, hear its caption. Same thing."),
    "object-detection": ("Hawk-Eye Monocle", "trinket", "Draws a box around anything worth noticing."),
    "protein-structure": ("Elixir of Folding", "potion", "One sip and the chain of amino acids snaps into shape."),
    "single-cell": ("Cell-Sorting Sieve", "trinket", "Ten thousand cells in, tidy little clusters out."),
    "control-theory": ("Governor's Gyroscope", "trinket", "Keeps anything upright, given feedback."),
    "state-estimation": ("Kalman Compass", "trinket", "Points where you probably are, and how sure it is."),
    "world-models": ("Dreaming Orb", "trinket", "Imagines the future so the golem can practice in its sleep."),
    "sim2real": ("Bridge-Stone", "trinket", "Carries what was learned in dreams into the real world. Mostly."),
}
DOMAIN_TEMPLATE: dict[str, tuple[str, ItemKind]] = {
    "math": ("Tome of", "tome"), "foundations": ("Scroll of", "tome"), "classical": ("Rune of", "trinket"),
    "tools": ("Tinker's", "weapon"), "deep-learning": ("Neural Charm of", "trinket"), "rl": ("Token of", "trinket"),
    "agents": ("Sigil of", "trinket"), "vision": ("Lens of", "trinket"), "life-science": ("Elixir of", "potion"),
    "physical-ai": ("Cog of", "trinket"), "side-quest": ("Wanderer's Compass of", "trinket"),
}


def depths(g: Graph) -> dict[str, int]:
    """Longest prerequisite chain below each concept (roots = 0)."""
    parents: dict[str, list[str]] = {}
    for e in g.edges:
        parents.setdefault(e.concept, []).append(e.prereq)
    memo: dict[str, int] = {}

    def d(c: str) -> int:
        if c not in memo:
            memo[c] = 0
            memo[c] = 1 + max((d(p) for p in parents.get(c, [])), default=-1)
        return memo[c]

    return {c.id: d(c.id) for c in g.concepts}


RARITIES: list[Rarity] = ["common", "uncommon", "rare", "epic", "legendary"]


def rarity(depth: int, max_depth: int) -> Rarity:
    """Deeper in the prerequisite chain = rarer, in five equal bands of the deepest chain."""
    return RARITIES[min(4, depth * 5 // (max_depth + 1))]


def item_for(concept_id: str, g: Graph) -> Item:
    c = next(c for c in g.concepts if c.id == concept_id)
    stat = DOMAIN_STAT.get(c.domain, "WIS")
    if concept_id in CATALOG:
        name, kind, flavor = CATALOG[concept_id]
    else:
        prefix, kind = DOMAIN_TEMPLATE.get(c.domain, ("Relic of", "trinket"))
        name, flavor = f"{prefix} {c.name}", f"Earned by mastering {c.name}."
    d = depths(g)
    return Item(id=f"item-{concept_id}", concept_id=concept_id, name=name, kind=kind,
                rarity=rarity(d.get(concept_id, 0), max(d.values(), default=0)), flavor=flavor, stat=stat)


# ---------- character & profile ----------

class Character(BaseModel):
    name: str = Field(min_length=1, max_length=24)
    class_id: str
    created: datetime = Field(default_factory=datetime.now)


class NewCharacter(BaseModel):
    name: str = Field(min_length=1, max_length=24)
    class_id: str


class Profile(BaseModel):
    character: Character | None
    hero_class: HeroClass | None
    level: int
    xp: int
    xp_into_level: int
    xp_for_next: int
    stats: dict[Stat, int]
    items: list[Item]
    position: str | None  # concept id the hero stands on (latest activity)
    quests: list[str]  # concept ids worth doing next, best first


def get_character() -> Character | None:
    raw = store.load("character")
    return Character(**raw) if raw else None


def create_character(new: NewCharacter) -> Character:
    if new.class_id not in CLASS_BY_ID:
        raise ValueError(f"unknown class {new.class_id}")
    ch = Character(name=new.name.strip(), class_id=new.class_id)
    store.save("character", ch)
    return ch


def level_for(xp: int) -> tuple[int, int, int]:
    """(level, xp into this level, xp needed for the next). Level L -> L+1 costs 100 * L."""
    level, rest = 1, xp
    while rest >= 100 * level:
        rest -= 100 * level
        level += 1
    return level, rest, 100 * level


def profile() -> Profile:
    g = kgraph.get_graph()
    domain = {c.id: c.domain for c in g.concepts}
    ch = get_character()
    cls = CLASS_BY_ID.get(ch.class_id) if ch else None
    focus = set(cls.focus_domains) if cls else set()

    events = sorted(mastery.events(), key=lambda e: e.at)
    xp = sum(round(e.score * 50 * (FOCUS_XP_MULT if domain.get(e.concept_id) in focus else 1)) for e in events)
    level, into, need = level_for(xp)

    scores = mastery.scores()
    stats = {s: 1 for s in STATS}
    for cid, s in scores.items():
        if cid in domain:
            stats[DOMAIN_STAT.get(domain[cid], "WIS")] += round(s * 3)
    if cls:
        stats[cls.main_stat] += 2

    mastered = [cid for cid, s in scores.items() if s >= kgraph.MASTERED and cid in domain]
    d = depths(g)
    items = sorted((item_for(cid, g) for cid in mastered), key=lambda i: -d.get(i.concept_id, 0))

    view = kgraph.view()
    state = {s.concept_id: s.state for s in view.statuses}
    parents: dict[str, list[str]] = {}
    for e in g.edges:
        parents.setdefault(e.concept, []).append(e.prereq)
    gaps = [c for c, s in state.items() if s == "gap"]
    frontier = [c.id for c in g.concepts
                if c.domain in focus and state.get(c.id) in ("unknown", "in_course")
                and all(state.get(p) == "mastered" for p in parents.get(c.id, []))]
    from app.learning import planner  # local import: planner doesn't depend on rpg, keep it that way
    quests = (planner.todays_concepts()  # what today's study plan schedules comes first
              + sorted(gaps, key=lambda c: (domain.get(c) not in focus, d.get(c, 0)))
              + sorted(frontier, key=lambda c: d.get(c, 0)))

    return Profile(character=ch, hero_class=cls, level=level, xp=xp, xp_into_level=into, xp_for_next=need,
                   stats=stats, items=items, position=events[-1].concept_id if events else None,
                   quests=list(dict.fromkeys(quests))[:8])

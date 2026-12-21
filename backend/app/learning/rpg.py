"""RPG layer: hero classes, personality quiz, items, XP/levels, stats. Owner: B.

Everything except the chosen character is *derived* from mastery events and the graph, so
progress can never drift out of sync with what the user actually learned.
"""
from datetime import date, datetime, timedelta
from typing import Literal

from pydantic import BaseModel, Field

from app.knowledge import graph as kgraph
from app.learning import jku
from app.shared import mastery, store, study
from app.shared.schemas import Graph

Stat = Literal["INT", "WIS", "ARC", "CUN", "VIT", "CRF"]
STATS: list[Stat] = ["INT", "WIS", "ARC", "CUN", "VIT", "CRF"]
STAT_NAMES = {"INT": "Intellect", "WIS": "Wisdom", "ARC": "Arcana", "CUN": "Cunning", "VIT": "Vitality", "CRF": "Craft"}
# Which stat a curriculum module trains (game mechanics; matched on the JKU module id, first hit wins).
MODULE_STAT: list[tuple[str, Stat]] = [
    ("mathemati", "INT"), ("simulation", "INT"), ("machine-learning-and-perception", "ARC"),
    ("knowledge-representation", "WIS"), ("symbolic", "WIS"), ("seminar", "WIS"), ("thesis", "WIS"),
    ("life-science", "VIT"), ("ai-and-society", "CUN"), ("gender", "CUN"), ("special-topics", "CUN"),
    ("embedded", "CRF"), ("mechatronics", "CRF"), ("computer", "CRF"), ("data-science", "CRF"),
    ("practical", "CRF"), ("basics", "CRF"),
]


def stat_for(domain: str) -> Stat:
    return next((st for key, st in MODULE_STAT if key in (domain or "")), "WIS")


Rarity = Literal["common", "uncommon", "rare", "epic", "legendary"]
ItemKind = Literal["weapon", "armor", "trinket", "tome", "potion"]


# ---------- classes ----------

TalentEffect = Literal["xp_class", "xp_spec", "reveal", "rarity_up"]


class Specialization(BaseModel):
    """Like a sub-class: a sub-track of the class's field. Switch freely at the Academy."""
    id: str
    name: str
    focus: str  # one line: what you get good at
    concept_ids: list[str]
    perk: str
    course_names: list[str] = []  # same order as concept_ids (JKU course names)


class Talent(BaseModel):
    id: str
    name: str
    level: int  # unlocks at this hero level
    effect: TalentEffect
    description: str


class HeroClass(BaseModel):
    id: str
    name: str
    track: str  # the real-world focus, e.g. "Computer Vision"
    description: str
    focus_domains: list[str]
    main_stat: Stat
    color: str  # hex, used for the hero sprite
    role: str = ""  # how this class plays (studies)
    weapon: str = ""  # signature weapon
    specs: list[Specialization] = []
    talents: list[Talent] = []


MSC = "ai-msc/"
TRACK = MSC + "elective-tracks/"
CORE = MSC + "machine-learning-and-perception"
# Curriculum 2025 (UK 066/993, studienhandbuch.jku.at/text/1283) §1(3)-(4): one compulsory core subject and four
# elective tracks; track 3 has two foci. `track` and the quoted descriptions are the curriculum's own words.
# The fantasy class names, weapons and colors are game flavor only.
CLASSES = [
    HeroClass(id="neuromancer", name="Neuromancer", track="Machine Learning and Perception (compulsory subject)",
              main_stat="ARC", color="#b46ef0", focus_domains=[CORE],
              description="“Methodical education in modern developments in the field of AI, in particular in deep "
                          "learning.” (Curriculum §1)"),
    HeroClass(id="seer", name="Seer", track="AI for Simulation", main_stat="INT", color="#4ea8de",
              focus_domains=[TRACK + "ai-for-simulation", MSC + "area-of-specialization/ai-for-simulation"],
              description="“Students learn to use AI techniques for simulations, comprising methods for computational "
                          "fluid dynamics, particle simulations, multiphysics, and in general ordinary and partial "
                          "differential equations.” (Curriculum §1)"),
    HeroClass(id="artificer", name="Artificer", track="Embedded Intelligence and Signal Processing", main_stat="CRF",
              color="#f78154", focus_domains=[TRACK + "embedded-intelligence-and-signal-processing"],
              description="“Students learn skills and tools to embed AI into sensors and devices in order to make "
                          "machines, production lines, and even factories more intelligent.” (Curriculum §1)"),
    HeroClass(id="summoner", name="Summoner", track="Symbolic AI and Mathematical Foundations · focus Symbolic AI",
              main_stat="WIS", color="#e84a5f",
              focus_domains=[TRACK + "symbolic-ai-and-mathematical-foundations/symbolic-ai"],
              description="“Classical methods in AI rely on symbolic reasoning based on logic and mathematics … "
                          "deductive reasoning, including model checking and theorem proving.” (Curriculum §1)"),
    HeroClass(id="sage", name="Rune Sage", track="Symbolic AI and Mathematical Foundations · focus Mathematical Foundations",
              main_stat="INT", color="#f2c14e",
              focus_domains=[TRACK + "symbolic-ai-and-mathematical-foundations/mathematical-foundations"],
              description="“Students can focus on specialized mathematical topics in the fields of analysis, numerics, "
                          "and statistics, which underpin modern AI technologies.” (Curriculum §1)"),
    HeroClass(id="alchemist", name="Alchemist", track="AI and Life Sciences", main_stat="VIT", color="#5fd068",
              focus_domains=[TRACK + "ai-and-life-sciences", MSC + "area-of-specialization/life-sciences"],
              description="“Students learn to apply AI techniques in medicine, biology, biotechnology, genomics, "
                          "genetics, and other life science fields.” (Curriculum §1)"),
]
FOCUS_XP_MULT = 1.5
SPEC_XP_MULT = 2.0
TALENT_LEVELS: dict[TalentEffect, int] = {"xp_class": 1, "xp_spec": 2, "reveal": 4, "rarity_up": 6}


ROLES = {  # game flavor: how each class plays, and its signature weapon
    "neuromancer": ("Goes deep: builds and trains networks until they learn.", "Neural Orb"),
    "seer": ("Simulates worlds before they happen: fluids, particles, equations.", "Crystal Lens"),
    "artificer": ("Puts intelligence into sensors, devices and machines.", "Clockwork Hammer"),
    "summoner": ("Binds logic spirits: proofs, model checking, reasoning.", "Pact Grimoire"),
    "sage": ("Masters the old runes beneath it all: analysis, numerics, statistics.", "Rune Staff"),
    "alchemist": ("Brews models for medicine, biology and genomics.", "Alembic Flask"),
}
TALENT_NAMES = {
    "neuromancer": ("Layered Mind", "Night Vision", "Neural Forging"),
    "seer": ("Clear Sight", "Far Sight", "Prismatic Gems"),
    "artificer": ("Steady Hands", "Survey Drone", "Masterwork Gears"),
    "summoner": ("Pact of Words", "Scrying Familiar", "Bound Artifacts"),
    "sage": ("Old Runes", "Ancient Maps", "Runeforged Relics"),
    "alchemist": ("Living Reagents", "Field Notes", "Philosopher's Touch"),
}


def _specs_for(cls: HeroClass) -> list[Specialization]:
    """One specialization per curriculum module the class covers, listing that module's courses."""
    specs = []
    for mid in cls.focus_domains:
        mod, cs = jku.modules().get(mid), jku.module_courses(mid)
        if not mod or not cs:
            continue
        ects = sum(c.get("ects") or 0 for c in cs)
        specs.append(Specialization(
            id=mid.rsplit("/", 1)[-1] + ("-pool" if "/area-of-specialization/" in mid else ""),
            name=mod["name"] + (" (elective pool)" if "/area-of-specialization/" in mid else ""),
            focus=f"{len(cs)} courses, {ects:g} ECTS in the Studienhandbuch.",
            concept_ids=[c["id"] for c in cs], course_names=[c["name"] for c in cs],
            perk="Double XP on these courses from level 2."))
    return specs


# The tracks are Master's tracks. So bachelor students have a home on their map too, each class also calls the closest
# Bachelor module home (game mechanics, not an official mapping). Added after the specs, which stay Master-only.
BSC = "ai-bsc/"
BSC_HOME = {
    "neuromancer": BSC + "machine-learning-and-perception", "sage": BSC + "mathematics",
    "seer": BSC + "area-of-specialization/mathematics", "artificer": BSC + "area-of-specialization/mechatronics",
    "summoner": BSC + "knowledge-representation-and-reasoning", "alchemist": BSC + "area-of-specialization/life-sciences",
}
for _c in CLASSES:
    _c.role, _c.weapon = ROLES[_c.id]
    _c.specs = _specs_for(_c)
    _c.focus_domains.append(BSC_HOME[_c.id])
    n0, n2, n3 = TALENT_NAMES[_c.id]
    _c.talents = [
        Talent(id="xp_class", name=n0, level=1, effect="xp_class",
               description="+50% XP in your home regions."),
        Talent(id="xp_spec", name="Discipline", level=2, effect="xp_spec",
               description="Double XP on your specialization's courses."),
        Talent(id="reveal", name=n2, level=4, effect="reveal",
               description="Lifts the fog over every region your specialization needs."),
        Talent(id="rarity_up", name=n3, level=6, effect="rarity_up",
               description="Treasures from your specialization drop one rarity tier higher."),
    ]
CLASS_BY_ID = {c.id: c for c in CLASSES}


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
       neuromancer="Train a network on a thousand dragon sightings until it predicts the next move",
       seer="Simulate the whole mountain, wind and rockfall included, before taking a step",
       artificer="Scatter sensors along the pass and let them tell you where it sleeps",
       summoner="Prove, step by logical step, that there is a safe path",
       sage="Work out the exact numbers: speed, distance, odds",
       alchemist="Study its biology: what does it eat, what makes it sick?"),
    _q("The kind of problem that keeps you up at night:",
       neuromancer="Why deep networks learn at all, and how to make them learn better",
       seer="Fluids, particles and equations too big to solve by hand",
       artificer="Making machines and factories smarter from their own sensor data",
       summoner="Making sure a system is provably correct, not just probably",
       sage="The analysis, numerics and statistics underneath every method",
       alchemist="Proteins, drugs, medical images and patients"),
    _q("In an adventuring party you are the one who…",
       neuromancer="Goes deepest into the dungeon for the most powerful artifact",
       seer="Has already played out every possible battle in their head",
       artificer="Rigs the camp with tripwires that report everything",
       summoner="Writes the rules of the pact so no one can cheat",
       sage="Checks every calculation before anyone moves",
       alchemist="Keeps everyone alive with careful experiments"),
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


# Item kind by the stat the module trains (game mechanics). Names are "<kind word> of <course name>".
KIND_BY_STAT: dict[Stat, tuple[str, ItemKind]] = {
    "INT": ("Tome", "tome"), "WIS": ("Scroll", "tome"), "ARC": ("Charm", "trinket"),
    "CUN": ("Seal", "trinket"), "VIT": ("Elixir", "potion"), "CRF": ("Tool", "weapon"),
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


def item_for(concept_id: str, g: Graph | None = None, domain: str | None = None) -> Item:
    """The treasure for mastering a concept. JKU courses: flavor is the course's first published learning outcome,
    rarity its curriculum year (B1 common .. M2 legendary). Anything else: a plain relic, rarity by graph depth."""
    c = jku.course(concept_id)
    if c:
        stat = stat_for(c["module_id"])
        word, kind = KIND_BY_STAT[stat]
        sk = c["skills"][0] if c["skills"] else None
        flavor = (f"“{sk['title']}”" + (f" ({sk['k']})" if sk["k"] else "") + " · Studienhandbuch") if sk \
            else "From the JKU Studienhandbuch."
        y = jku.year(concept_id)
        return Item(id=f"item-{concept_id}", concept_id=concept_id, name=f"{word} of {c['name']}", kind=kind,
                    rarity=RARITIES[min(4, max(0, y - 1))] if y else "common", flavor=flavor, stat=stat)
    g = g or kgraph.get_graph()
    node = next((x for x in g.concepts if x.id == concept_id), None)
    name = node.name if node else concept_id
    d = depths(g)
    return Item(id=f"item-{concept_id}", concept_id=concept_id, name=f"Relic of {name}", kind="trinket",
                rarity=rarity(d.get(concept_id, 0), max(d.values(), default=0)),
                flavor=f"Earned by mastering {name}.", stat=stat_for(domain or (node.domain if node else "")))


# ---------- character & profile ----------

class Character(BaseModel):
    name: str = Field(min_length=1, max_length=24)
    class_id: str
    spec_id: str | None = None
    created: datetime = Field(default_factory=datetime.now)


class NewCharacter(BaseModel):
    name: str = Field(min_length=1, max_length=24)
    class_id: str
    spec_id: str | None = None  # default: the class's first specialization


class Profile(BaseModel):
    character: Character | None
    hero_class: HeroClass | None
    level: int
    xp: int
    xp_into_level: int
    xp_for_next: int
    stats: dict[Stat, int]
    spec: Specialization | None = None
    talents_unlocked: list[str] = []  # talent ids
    revealed_domains: list[str] = []  # fog lifted here by the "reveal" talent
    items: list[Item]
    position: str | None  # concept id the hero stands on (latest activity)
    quests: list[str]  # concept ids worth doing next, best first
    streak_days: int = 0


def get_character() -> Character | None:
    raw = store.load("character")
    return Character(**raw) if raw else None


def create_character(new: NewCharacter) -> Character:
    cls = CLASS_BY_ID.get(new.class_id)
    if not cls:
        raise ValueError(f"unknown class {new.class_id}")
    spec_ids = [sp.id for sp in cls.specs]
    if new.spec_id and new.spec_id not in spec_ids:
        raise ValueError(f"{cls.name} has no specialization {new.spec_id}")
    ch = Character(name=new.name.strip(), class_id=new.class_id, spec_id=new.spec_id or spec_ids[0])
    store.save("character", ch)
    return ch


def set_spec(spec_id: str) -> Character:
    """Switch specialization at the Academy: free, any time, progress is kept."""
    ch = get_character()
    if not ch:
        raise ValueError("create a character first")
    if spec_id not in [sp.id for sp in CLASS_BY_ID[ch.class_id].specs]:
        raise ValueError(f"{CLASS_BY_ID[ch.class_id].name} has no specialization {spec_id}")
    ch.spec_id = spec_id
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
    # Concept -> region. JKU courses are known here even while the graph still serves older concepts.
    domain = {**{cid: c["module_id"] for cid, c in jku.courses().items()}, **{c.id: c.domain for c in g.concepts}}
    ch = get_character()
    cls = CLASS_BY_ID.get(ch.class_id) if ch else None
    focus = set(cls.focus_domains) if cls else set()
    spec = next((sp for sp in cls.specs if sp.id == ch.spec_id), cls.specs[0] if cls.specs else None) if cls and ch else None
    spec_concepts = set(spec.concept_ids) if spec else set()

    # XP in time order: talents unlock as you level, and only boost XP earned after they unlock.
    events = sorted(mastery.events(), key=lambda e: e.at)
    active_days = {e.at.date() for e in events}
    streak_cursor = date.today()
    if streak_cursor not in active_days:
        streak_cursor -= timedelta(days=1)  # today's streak remains visible before today's first study session
    streak_days = 0
    while streak_cursor in active_days:
        streak_days += 1
        streak_cursor -= timedelta(days=1)
    xp = 0
    for e in events:
        lvl = level_for(xp)[0]
        mult = 1.0
        if cls and domain.get(e.concept_id) in focus and lvl >= TALENT_LEVELS["xp_class"]:
            mult = FOCUS_XP_MULT
        if e.concept_id in spec_concepts and lvl >= TALENT_LEVELS["xp_spec"]:
            mult = SPEC_XP_MULT
        xp += round(e.score * 50 * mult)
    level, into, need = level_for(xp)
    unlocked = [t.id for t in (cls.talents if cls else []) if level >= t.level]
    revealed = sorted({domain[c] for c in spec_concepts if c in domain}
                      | {domain[a] for c in spec_concepts if c in domain for a in kgraph.ancestors(g, c)}) \
        if "reveal" in unlocked else []

    scores = mastery.scores()
    stats = {s: 1 for s in STATS}
    for cid, s in scores.items():
        if cid in domain:
            stats[stat_for(domain[cid])] += round(s * 3)
    if cls:
        stats[cls.main_stat] += 2

    mastered = [cid for cid, s in scores.items() if s >= kgraph.MASTERED and cid in domain]
    d = depths(g)
    items = [item_for(cid, g, domain.get(cid)) for cid in mastered]
    if "rarity_up" in unlocked:
        items = [i.model_copy(update={"rarity": RARITIES[min(4, RARITIES.index(i.rarity) + 1)]})
                 if i.concept_id in spec_concepts else i for i in items]
    items.sort(key=lambda i: (-RARITIES.index(i.rarity), -d.get(i.concept_id, 0)))

    view = kgraph.view()
    state = {s.concept_id: s.state for s in view.statuses}
    parents: dict[str, list[str]] = {}
    for e in g.edges:
        parents.setdefault(e.concept, []).append(e.prereq)
    gaps = [c for c, s in state.items() if s == "gap"]
    frontier = [c.id for c in g.concepts
                if c.domain in focus and state.get(c.id) in ("unknown", "in_course")
                and all(state.get(p) == "mastered" for p in parents.get(c.id, []))]
    mine = MSC if study.get().level == "master" else BSC
    from app.learning import planner  # local import: planner doesn't depend on rpg, keep it that way
    quests = (planner.todays_concepts()  # what today's study plan schedules comes first
              + sorted(gaps, key=lambda c: (domain.get(c) not in focus, d.get(c, 0)))
              + sorted(frontier, key=lambda c: (not c.startswith(mine), jku.year(c), d.get(c, 0))))

    return Profile(character=ch, hero_class=cls, level=level, xp=xp, xp_into_level=into, xp_for_next=need,
                   stats=stats, spec=spec, talents_unlocked=unlocked, revealed_domains=revealed, items=items, position=events[-1].concept_id if events else None,
                   quests=list(dict.fromkeys(quests))[:8], streak_days=streak_days)

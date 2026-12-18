"""RPG layer: hero classes, personality quiz, items, XP/levels, stats. Owner: B.

Everything except the chosen character is *derived* from mastery events and the graph, so
progress can never drift out of sync with what the user actually learned.
"""
from datetime import date, datetime, timedelta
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

TalentEffect = Literal["xp_class", "xp_spec", "reveal", "rarity_up"]


class Specialization(BaseModel):
    """Like a sub-class: a sub-track of the class's field. Switch freely at the Academy."""
    id: str
    name: str
    focus: str  # one line: what you get good at
    concept_ids: list[str]
    perk: str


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
FOCUS_XP_MULT = 1.5
SPEC_XP_MULT = 2.0
TALENT_LEVELS: dict[TalentEffect, int] = {"xp_class": 1, "xp_spec": 2, "reveal": 4, "rarity_up": 6}


def _spec(id, name, focus, concepts, perk):
    return Specialization(id=id, name=name, focus=focus, concept_ids=concepts, perk=perk)


CLASS_DETAILS: dict[str, dict] = {
    "sage": dict(
        role="Patient and precise. Wins with baselines, proofs and honest error bars.", weapon="Rune Staff",
        talents=["Old Runes", "Discipline", "Ancient Maps", "Runeforged Relics"],
        specs=[_spec("oracle", "Oracle of Inference", "Probability, estimation and knowing how sure you are.",
                     ["probability", "statistics", "mle", "bayesian-inference", "cross-validation", "eval-metrics",
                      "em-algorithm", "linear-regression", "logistic-regression"],
                     "Sees through noise: every estimate comes with its uncertainty."),
               _spec("warden", "Forest Warden", "Trees, margins and tabular data that just works.",
                     ["decision-trees", "ensembles", "knn", "svm", "clustering", "pca", "regularization", "bias-variance"],
                     "Commands the random forest: many weak learners, one strong verdict.")]),
    "neuromancer": dict(
        role="Goes deep. Builds and trains networks, layer by layer, until they learn.", weapon="Neural Orb",
        talents=["Layered Mind", "Discipline", "Night Vision", "Neural Forging"],
        specs=[_spec("architect", "Architect", "Network designs: convolutions, recurrence, attention.",
                     ["mlp", "cnn", "rnn", "attention", "transformers", "autoencoders", "embeddings", "graph-neural-networks"],
                     "Designs the shape of thought: knows which architecture fits which beast."),
               _spec("tuner", "Gradient Tuner", "Training itself: losses, gradients and optimizers.",
                     ["optimization", "gradient-descent", "sgd-optimizers", "backpropagation", "loss-functions",
                      "regularization", "multivariable-calculus"],
                     "Feels the loss landscape: never overshoots a valley.")]),
    "seer": dict(
        role="Observant. Turns pixels into meaning, and meaning back into pictures.", weapon="Crystal Lens",
        talents=["Clear Sight", "Discipline", "Far Sight", "Prismatic Gems"],
        specs=[_spec("lensmaster", "Lensmaster", "Seeing: detection, segmentation, vision transformers.",
                     ["image-processing", "cnn", "object-detection", "segmentation", "vision-transformers", "clip"],
                     "Nothing in the frame escapes: every object boxed, every pixel labeled."),
               _spec("dreamweaver", "Dreamweaver", "Generating: VAEs, GANs and diffusion.",
                     ["autoencoders", "vae", "gans", "diffusion", "clip"],
                     "Paints from noise: conjures images that never existed.")]),
    "summoner": dict(
        role="A strategist. Binds language spirits to tools and sends them off to act.", weapon="Pact Grimoire",
        talents=["Pact of Words", "Discipline", "Scrying Familiar", "Bound Artifacts"],
        specs=[_spec("spiritbinder", "Spiritbinder", "Agents: tools, planning, many agents, evaluation.",
                     ["tool-use-agents", "agent-planning", "multi-agent-systems", "agent-evals", "mdp", "q-learning"],
                     "Spirits obey: agents that plan, use tools and check their own work."),
               _spec("wordsmith", "Wordsmith", "Language models: prompting, retrieval, preference tuning.",
                     ["language-models", "prompting", "rag", "rlhf", "embeddings", "transformers", "attention"],
                     "Every word lands: prompts, retrieval and tuning that make oracles truthful.")]),
    "alchemist": dict(
        role="An experimenter. Brews models from sequences, cells and molecules.", weapon="Alembic Flask",
        talents=["Living Reagents", "Discipline", "Field Notes", "Philosopher's Touch"],
        specs=[_spec("geneweaver", "Geneweaver", "Sequences and proteins: the language of life.",
                     ["bioinformatics", "biological-sequence-models", "protein-structure", "transformers", "attention"],
                     "Reads the code of life: folds proteins in the mind's eye."),
               _spec("cellwright", "Cellwright", "Cells and molecules: single-cell maps, molecular graphs.",
                     ["single-cell", "molecular-ml", "graph-neural-networks", "clustering", "pca", "statistics"],
                     "Sorts ten thousand cells before breakfast, then designs a molecule.")]),
    "artificer": dict(
        role="A builder. Makes golems that sense, plan and move in the real world.", weapon="Clockwork Hammer",
        talents=["Steady Hands", "Discipline", "Survey Drone", "Masterwork Gears"],
        specs=[_spec("golemsmith", "Golemsmith", "Robots: control, state estimation, imitation.",
                     ["control-theory", "state-estimation", "imitation-learning", "vla-models", "bayesian-inference"],
                     "Golems that stay upright: steady control, honest state estimates."),
               _spec("simwalker", "Simwalker", "Learning by doing: RL, world models, sim-to-real.",
                     ["mdp", "policy-gradient", "q-learning", "world-models", "sim2real"],
                     "Trains in dreams, wins in reality: crosses the sim-to-real gap.")]),
}

for _c in CLASSES:
    _d = CLASS_DETAILS[_c.id]
    _c.role, _c.weapon, _c.specs = _d["role"], _d["weapon"], _d["specs"]
    n0, _, n2, n3 = _d["talents"]
    _c.talents = [
        Talent(id="xp_class", name=n0, level=1, effect="xp_class",
               description=f"+50% XP in your home regions."),
        Talent(id="xp_spec", name="Discipline", level=2, effect="xp_spec",
               description="Double XP on your specialization's concepts."),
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
    domain = {c.id: c.domain for c in g.concepts}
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
            stats[DOMAIN_STAT.get(domain[cid], "WIS")] += round(s * 3)
    if cls:
        stats[cls.main_stat] += 2

    mastered = [cid for cid, s in scores.items() if s >= kgraph.MASTERED and cid in domain]
    d = depths(g)
    items = [item_for(cid, g) for cid in mastered]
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
    from app.learning import planner  # local import: planner doesn't depend on rpg, keep it that way
    quests = (planner.todays_concepts()  # what today's study plan schedules comes first
              + sorted(gaps, key=lambda c: (domain.get(c) not in focus, d.get(c, 0)))
              + sorted(frontier, key=lambda c: d.get(c, 0)))

    return Profile(character=ch, hero_class=cls, level=level, xp=xp, xp_into_level=into, xp_for_next=need,
                   stats=stats, spec=spec, talents_unlocked=unlocked, revealed_domains=revealed, items=items, position=events[-1].concept_id if events else None,
                   quests=list(dict.fromkeys(quests))[:8], streak_days=streak_days)

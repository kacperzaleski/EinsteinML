# EinsteinML: shared vision (v2, 2026-12-18)

One sentence: **EinsteinML helps you ace your next assignment and exercise presentation.**
The knowledge is fixed; the path through it is built for you, from where you stand today.

It is not Duolingo. There's no daily streak for its own sake. Every quiz, interview, and tutor session
exists because a deliverable needs a topic and you don't own that topic yet.

## 1. What changes

| Today | Next |
|---|---|
| Map shows every ontology concept as a landmark, grouped by domain (round world) | One **Path** view: a left-to-right DAG that ends in your deliverables |
| Basics (overfitting, statistics) look as big as course topics | Basics show up only if a **drill-down** (hard question first, then prerequisites) shows they're needed |
| Map, Skill Tree, Planner, and Course explorer are separate tabs | **One unified view opens the game.** Quiz, interview, and tutor open from a node; the other tabs go under "More tools" |
| Concepts come from a 68-node generic ontology | The baseline is **what we scraped from Moodle**: your courses' lectures → topics → prerequisites, and your real assignments |

## 2. The unified view (what opens when you open the game)

It's built from **View C, the Submission coach** (`docs/variants/v3-submit.html`), which we both liked:

```
   known ┐                                              ┌─ sub-task 1 ─┐
 (folded)├─ topic ── topic ──┬── topic ─────────────────┤              ├─▶ Assignment 3   due Fri
         │                   └── topic ── topic ────────┤─ sub-task 2 ─┘     (boss node)
         └─ topic ─────────────────────────────────────── exercise 4: present task 2b  Tue
   ◀── prerequisites ──────────── frontier (glows) ──────── what you must hand in ──▶
```

- **Right edge = deliverables**: assignments, exercise checklists (what you present in the UE), quizzes,
  presentations. Each one is split into **sub-tasks**, each linked to the topics it needs, the same split
  that View C has. This split is the heart of the app.
- **Moving left = prerequisites** of those topics, only as deep as needed (see §3).
- **Node colors** (View C legend): known · partial · gap · unchecked (fog). Known subtrees fold.
- **Frontier**: topics whose prerequisites are all fine but which are not known yet. "Next step" picks from
  here, ordered by the earliest deadline.
- **Side panel on click** (View C's right pane): sub-task text, needed topics, lecture slides/pages,
  and the buttons *Check me* (adaptive interview), *Quiz*, *Tutor (hint → teach → solution)*.
- **Game layer on top, not instead**: deliverables are boss nodes, XP for closing gaps, items for mastered
  topics, course = region colour or banner. Fog covers deliverables that aren't open yet. The path is a
  tree/DAG you can see growing, not a round world map.
- Quiz/SRS stays, but only for topics on an open path or ones you recently fixed (keep them fresh until the deadline).

## 3. Knowledge baseline and depth: drill down with questions

**Baseline = what we scraped from Moodle.** The fixed knowledge is the student's own courses as they appear
in Moodle: course → VL/UE → lecture/session → topics (from the slide decks) → prerequisites, plus every
assignment, exercise checklist and quiz with its due date and status (`data/moodle/`, turned into topics and
sub-tasks by `scripts/variants/v3_submit.py` and `scripts/splits/`). The generic ontology is only a
cross-link (`concept_ids`), not the source. The demo uses a small anonymised copy in `fixtures/path_demo.json`.

**Depth = found by asking, not guessed.** We don't decide the cutoff from the student's level. We find it
with questions, top-down:

1. **Start hard.** For a sub-task, ask one hard question on its topic, at the level the assignment needs.
2. **If they can answer, stop.** The topic and everything under it count as known. No deeper questions.
3. **If they can't, drill down.** Ask about the topic's direct prerequisites, each with its own question.
   Each prerequisite they answer is known, and that branch stops there. Each one they fail, we drill into further.
4. **Stop at the boundary.** The drill ends when every failing branch reaches topics the student knows,
   or a leaf. The deepest failed topics whose prerequisites are all known are **where explaining starts**.
   The path from there up to the sub-task is the learning path, and the tutor teaches it in that order.
5. **Budget.** At most ~6–10 questions per drill (View C's question budget). Spend them where the uncertainty
   is: one question per prerequisite, siblings before grandchildren. A partial answer asks one follow-up before deciding.
6. **Reuse evidence.** Topics already known from earlier answers or quizzes (score ≥ 0.7) are not asked again.
   A pass on a harder topic marks its subtree known. A fail on an easier topic marks the topics above it as unknown too.

The graph only shows what the drill touched: known nodes fold up, the frontier (where explaining starts)
glows, and the rest stays in fog until a later drill gets there. So a master's student who answers the hard
question never sees overfitting. A student who fails it gets drilled down until we know where they stand.

The student's level (`StudyProfile.level`) only sets how hard the first question is and how the tutor talks,
not what we hide.

## 4. Data contract (proposal; changes to shared files need both humans' OK)

New, additive, in `backend/app/shared/schemas.py` + `frontend/src/shared/types.ts`:

```python
class Topic(BaseModel):          # fine-grained, course-specific; fixed knowledge
    id: str                      # "pm/vl/03/em-algorithm"
    name: str
    course_id: str
    lecture: str | None = None   # "VL 3 · EM" (+ slide pages in source)
    prereqs: list[str] = []      # topic ids
    concept_ids: list[str] = []  # links into the generic ontology, where they overlap
    level: Literal["bsc", "msc"] = "msc"

class SubTask(BaseModel):
    id: str; title: str; points: str = ""; topic_ids: list[str] = []

class Deliverable(BaseModel):    # generalises Assignment
    id: str; course_id: str; title: str
    kind: Literal["assignment", "exercise", "quiz", "presentation", "exam", "lab"]
    due: datetime | None = None
    status: Literal["open", "submitted", "overdue", "closed", "unknown"] = "unknown"
    url: str | None = None
    subtasks: list[SubTask] = []

PathState = Literal["known", "partial", "gap", "unchecked"]

class PathNode(BaseModel):
    id: str; kind: Literal["topic", "subtask", "deliverable", "folded"]
    label: str; state: PathState | None = None
    due: datetime | None = None; frontier: bool = False

class PathView(BaseModel):       # GET /api/path?weeks=4&depth=2
    nodes: list[PathNode]; edges: list[Edge]; next: list[str]  # frontier ids, by deadline
```

Drill-down endpoints (B's interview, reading A's topic graph):

```python
POST /api/drill/start  {subtask_id}           -> DrillStep {topic_id, question, budget_left}
POST /api/drill/answer {drill_id, answer}     -> DrillStep | DrillResult
class DrillResult(BaseModel):
    known: list[str]; gaps: list[str]
    start_here: list[str]   # deepest failed topics whose prereqs are known = where explaining starts
```

Every answer becomes a `MasteryEvent`, so the path and the quiz see it.

Without an API key, and without a private Moodle scrape, `GET /api/path` serves a small
**`fixtures/path_demo.json`** (one course, two assignments, ~20 topics) so the demo and both agents work.
The real data stays in `data/` (it is course material, never committed).

## 5. Who does what

**A (Knowledge): fixed knowledge + the cut**
1. Load View C's data (`scripts/variants/v3_submit.py` output) into the backend as `Topic`/`Deliverable`.
   Ship `fixtures/path_demo.json`.
2. `GET /api/path`: builds the DAG from deliverables backwards and marks state from mastery events (§3);
   exposes `prereqs(topic)` for the drill.
3. Map topics to ontology concepts (`concept_ids`) so interview/quiz/mastery keep working by concept.
4. Port View C's side panel (sub-tasks + topics + slides) as `frontend/src/knowledge/SubmissionPanel.tsx`.

**B (Learning): the game and the loop on top of the path**
1. `frontend/src/learning/PathScreen.tsx`: the DAG (left → right, dagre/elk layout), game skin, boss
   nodes, frontier glow. It becomes the first screen in `App.tsx`. Map/Skill Tree/Planner move under "More tools".
2. The drill-down interview (§3): hard question first, then drill into prerequisites on failure, within budget,
   then the tutor starts at `start_here`. The node buttons also open quiz and tutor with `params.topicId`/`subtaskId`.
3. Planner: order the frontier by deadline (EDF); "Next step" = first frontier node.
4. Onboarding: connect Moodle (or use the demo fixture), then run a first drill on the next deliverable.

**Joint, first:** agree on §4 and land it as one `contract:` commit, with the fixture, before either side builds on it.

## 6. Open questions for both humans

- Drill budget: is 6–10 questions per sub-task right, and do we drill per sub-task or once per assignment?
- Does an exercise presentation count as a deliverable of its own, or as a sub-task of the matching assignment?
- Does the old round world map stay as a fun extra under "More tools", or go away?

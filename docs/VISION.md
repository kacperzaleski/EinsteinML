# EinsteinML: shared vision (v2, 2026-12-18)

One sentence: **EinsteinML helps you ace your next assignment and exercise presentation.**
The knowledge is fixed; the path through it is built for you, from where you stand today.

It is not Duolingo. There's no daily streak for its own sake. Every quiz, interview, and tutor session
exists because a deliverable needs a topic and you don't own that topic yet.

## 1. What changes

| Today | Next |
|---|---|
| Map shows every ontology concept as a landmark, grouped by domain (round world) | One **Path** view: a left-to-right DAG that ends in your deliverables |
| Basics (overfitting, statistics) look as big as course topics | Basics a master's student can assume are **collapsed**; they open only when a probe shows a gap |
| Map, Skill Tree, Planner, and Course explorer are separate tabs | **One unified view opens the game.** Quiz, interview, and tutor open from a node; the other tabs go under "More tools" |
| Concepts come from a 68-node generic ontology | Topics come from **your courses** (JKU lectures → topics → prerequisites), linked to the ontology where they overlap |

## 2. The unified view (what opens when you open the game)

It's built from **View C, the Submission coach** (`docs/variants/v3-submit.html`), which we both liked:

```
 assumed ┐                                              ┌─ sub-task 1 ─┐
 (folded)├─ topic ── topic ──┬── topic ─────────────────┤              ├─▶ Assignment 3   due Fri
         │                   └── topic ── topic ────────┤─ sub-task 2 ─┘     (boss node)
         └─ topic ─────────────────────────────────────── exercise 4: present task 2b  Tue
   ◀── prerequisites ──────────── frontier (glows) ──────── what you must hand in ──▶
```

- **Right edge = deliverables**: assignments, exercise checklists (what you present in the UE), quizzes,
  presentations. Each one is split into **sub-tasks**, each linked to the topics it needs, the same split
  that View C has. This split is the heart of the app.
- **Moving left = prerequisites** of those topics, only as deep as needed (see §3).
- **Node colors** (View C legend): known · partial · gap · unchecked · assumed (folded).
- **Frontier**: topics whose prerequisites are all fine but which are not known yet. "Next step" picks from
  here, ordered by the earliest deadline.
- **Side panel on click** (View C's right pane): sub-task text, needed topics, lecture slides/pages,
  and the buttons *Check me* (adaptive interview), *Quiz*, *Tutor (hint → teach → solution)*.
- **Game layer on top, not instead**: deliverables are boss nodes, XP for closing gaps, items for mastered
  topics, course = region colour or banner. Fog covers deliverables that aren't open yet. The path is a
  tree/DAG you can see growing, not a round world map.
- Quiz/SRS stays, but only for topics on an open path or ones you recently fixed (keep them fresh until the deadline).

## 3. Depth: where the cutoff is

The knowledge graph is the same for everyone. What each student *sees* is a cut through it:

1. **Start from deliverables** due in the next N weeks (default: everything open this semester, sorted by due date).
2. **Walk back** through prerequisites from each sub-task's topics.
3. **Stop** at a node when any of these is true:
   - **Assumed by level.** A master's student is assumed to know the topics of the BSc AI curriculum
     (we have it: `fixtures/jku/curriculum.json`). A bachelor's student is assumed to know only the courses
     from earlier semesters they marked as passed. Assumed nodes fold into one stub per course: "Statistics (assumed)".
   - **Known by evidence.** An interview/quiz score ≥ 0.7, or a success that implies it
     (View C's adaptive interview already skips what successes imply).
   - **Depth limit.** At most 2 hops behind a sub-task topic by default; "show more" goes deeper.
4. **Re-open on evidence.** If a probe fails on a topic, its prerequisites unfold one level, even assumed ones.
   This is the "agent detects it" case. You can also open any node yourself ("I want to review this").

So overfitting is in the graph, but a master's student never sees it unless a failed answer points there.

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

PathState = Literal["assumed", "known", "partial", "gap", "unchecked"]

class PathNode(BaseModel):
    id: str; kind: Literal["topic", "subtask", "deliverable", "folded"]
    label: str; state: PathState | None = None
    due: datetime | None = None; frontier: bool = False

class PathView(BaseModel):       # GET /api/path?weeks=4&depth=2
    nodes: list[PathNode]; edges: list[Edge]; next: list[str]  # frontier ids, by deadline
```

`StudyProfile` gets `passed_courses: list[str] = []` (optional), which drives "assumed".

Without an API key, and without a private Moodle scrape, `GET /api/path` serves a small
**`fixtures/path_demo.json`** (one course, two assignments, ~20 topics) so the demo and both agents work.
The real data stays in `data/` (it is course material, never committed).

## 5. Who does what

**A (Knowledge): fixed knowledge + the cut**
1. Load View C's data (`scripts/variants/v3_submit.py` output) into the backend as `Topic`/`Deliverable`.
   Ship `fixtures/path_demo.json`.
2. `GET /api/path`: implements §3 (assumed by level, known by mastery events, depth limit, unfold on gap).
3. Map topics to ontology concepts (`concept_ids`) so interview/quiz/mastery keep working by concept.
4. Port View C's side panel (sub-tasks + topics + slides) as `frontend/src/knowledge/SubmissionPanel.tsx`.

**B (Learning): the game and the loop on top of the path**
1. `frontend/src/learning/PathScreen.tsx`: the DAG (left → right, dagre/elk layout), game skin, boss
   nodes, frontier glow. It becomes the first screen in `App.tsx`. Map/Skill Tree/Planner move under "More tools".
2. The node buttons open interview (adaptive, steps back into prerequisites on failure), quiz, and tutor,
   with `params.topicId`/`subtaskId`.
3. Planner: order the frontier by deadline (EDF); "Next step" = first frontier node.
4. Onboarding: ask level and passed courses, then save them to `StudyProfile`.

**Joint, first:** agree on §4 and land it as one `contract:` commit, with the fixture, before either side builds on it.

## 6. Open questions for both humans

- Depth default: is 2 hops right, or should it be "until the first known node"?
- Does an exercise presentation count as a deliverable of its own, or as a sub-task of the matching assignment?
- Does the old round world map stay as a fun extra under "More tools", or go away?

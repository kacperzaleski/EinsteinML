# Product direction and working plan

## Product goal

Einstein is a course-grounded study assistant that helps a student make progress on the next real assessment: an assignment, exercise presentation, exam, or project. It should recommend the next useful action from the student's current level and course context. Quizzes and review are available when requested or when evidence shows a gap; daily practice is not the product's main loop.

**The knowledge graph is curated and stable. The learning path is personal and changes with evidence.** A student sees only the relevant part of the graph for their course and next assessment. A master's student should not be sent through introductory material unless their work or diagnostic evidence shows that it is needed.

## Product model

Keep four things distinct:

1. **Knowledge graph:** curated concepts and prerequisite edges shared across courses. Concepts should be independently useful to learn or assess. Keep broad foundations available, but don't surface every foundation node in every course.
2. **Course map:** course topics, learning outcomes, assignments, presentations, dates, and rubrics mapped to graph concepts. Keep the source and uncertainty of extracted information so the student can correct it.
3. **Learner evidence:** prior experience and goals, diagnostic answers, tutor interactions, assignment practice, presentation rehearsal, and optional quiz results. Use this evidence to decide what is already known and what needs attention.
4. **Active study path:** a recomputed DAG slice for the current goal. Hide or de-emphasize demonstrated prerequisites, surface relevant gaps, and connect concepts to concrete work. Keep alternative branches available when a student asks to explore them.

Course imports should map topics onto existing concepts where possible. If a course contains a meaningful topic that the graph cannot represent, record it as an unmapped candidate for review. Don't silently create an uncontrolled per-student ontology.

## Main student loop

1. Add a course from a syllabus, course page, or Moodle export; review extracted topics, assessment requirements, and dates.
2. Select an upcoming assessment or learning goal. If there is little evidence about the student's current level, use a short diagnostic focused on that assessment's prerequisites.
3. Build a relevant prerequisite DAG and prioritize its nodes using assessment relevance, due date, demonstrated mastery, and effort.
4. Give one clear next action: work on an assignment step, explain a method, prepare a presentation, rehearse questions, or review a specific gap.
5. Update the path when new evidence arrives. Offer a targeted quiz or review when the student asks or the agent detects a likely gap.

Assignments and exercise presentations are first-class outcomes. Tutor and agent guidance should help students understand and prepare their work, with solution access governed by the existing attempt gate.

## Experience and navigation

- Make the home screen answer “What should I do next, and why?”
- Keep the primary choices small: next action, course/assessment context, and progress on its relevant concept branch.
- Use a DAG/tree for knowledge dependencies and mastery. A prerequisite can feed multiple later topics; the map must show that branching and progress.
- Keep the Road mockup's deadline-centered schedule as the time view: assignments are milestones and daily load is visible. Time runs in sequence; knowledge dependencies remain a DAG.
- Put broad exploration, optional quizzes, and side quests behind secondary navigation.
- Let Einstein explain recommendations and offer a way to correct the student's level or priorities.

## Current implementation

The shared checkout has a local-first course setup wizard for syllabus/PDF/HTML/Moodle `.mbz` input, editable extracted topics and assignments, graph mapping, and course confirmation. The planner already schedules around deadlines and prerequisite gaps. The learning side includes interviews and rubric scoring, tutor streaming and solution gating, quiz mastery evidence, streaks, voice input, and the Einstein agent panel. The current broad ontology contains 68 concepts and 108 prerequisite edges; the active path still needs to become assessment-centered and evidence-driven.

The existing [Road mockup](../frontend/src/learning/mockups/road.html) is a useful deadline and workload view. The knowledge DAG should provide the structure behind its assignments rather than forcing every topic into a linear road.

## Next implementation steps

1. **Make assessment imports complete:** capture submission type, requirements, due date, presentation/exercise-session date, rubric, and estimated effort when available. Keep the student review step.
2. **Add learner placement evidence:** reuse study profile and course context, then ask a small number of diagnostic questions only when needed. Allow a student to mark a prerequisite as already known.
3. **Build the active DAG:** start from assessment outcomes, walk prerequisite edges, skip demonstrated concepts, and rank remaining work by relevance, deadline, and estimated effort.
4. **Make the next action assessment-specific:** support assignment planning, step-by-step understanding, presentation outline and rehearsal, and targeted gap review.
5. **Feed progress back into the plan:** record evidence consistently across assignment practice, interviews, tutoring, presentations, and quizzes, then recompute the visible branch.
6. **Connect the selected overview to live data:** preserve the Road deadline view and show the relevant knowledge branch and mastery in it or beside it.

## Working from one machine

Treat this checkout and its `main` branch as the canonical workspace. Keep changes and documentation here, update `status/A.md` and `status/B.md` when work changes, and commit coherent checkpoints before switching machines. Do not commit `.env`; `.env.example` contains placeholders only. Coordinate before starting another checkout or parallel session so edits do not diverge.

## Current caveats

- The planner still needs reliable per-assignment effort estimates.
- The graph-to-plan path is not yet a full evidence-based DAG projection.
- Course extraction and concept matches need student review, especially when working offline.
- The GitHub remote could not be contacted from the current environment during the latest sync attempt; the cached `origin/main` may be behind.

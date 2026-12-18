// Owner: B. Local-first course import with an editable review before confirmation.
import { useEffect, useMemo, useState } from "react";
import type { Assignment, Concept, Course } from "../shared/types";
import type { ScreenProps } from "../shared/screen";
import { api } from "../shared/api";
import { confirmCourse, emptyAssignment, generateStarterCards, loadConcepts, loadPlanSummary, previewCourse } from "./courseSetup";

type Phase = "source" | "review" | "done";

function ConceptPicker({ concepts, selected, onChange, label }: {
  concepts: Concept[]; selected: string[]; onChange: (ids: string[]) => void; label: string;
}) {
  const [query, setQuery] = useState("");
  const visible = concepts.filter((concept) => `${concept.name} ${concept.id}`.toLowerCase().includes(query.toLowerCase()));
  return (
    <div className="course-concept-picker">
      <span className="small muted">{label}</span>
      <input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search concepts" />
      <div className="course-concept-options">
        {visible.map((concept) => (
          <label key={concept.id}><input type="checkbox" checked={selected.includes(concept.id)}
            onChange={() => onChange(selected.includes(concept.id)
              ? selected.filter((id) => id !== concept.id) : [...selected, concept.id])} /> {concept.name}</label>
        ))}
        {!visible.length && <span className="small muted">No matching concepts.</span>}
      </div>
    </div>
  );
}

export default function CourseSetupScreen({ navigate }: ScreenProps) {
  const [phase, setPhase] = useState<Phase>("source");
  const [semester, setSemester] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [url, setUrl] = useState("");
  const [course, setCourse] = useState<Course | null>(null);
  const [concepts, setConcepts] = useState<Concept[]>([]);
  const [conceptsLoaded, setConceptsLoaded] = useState(false);
  const [starterConceptIds, setStarterConceptIds] = useState<string[]>([]);
  const [llmAvailable, setLlmAvailable] = useState(false);
  const [cardCount, setCardCount] = useState(0);
  const [planSummary, setPlanSummary] = useState<{ assignments: number; scheduledToday: number } | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  useEffect(() => {
    loadConcepts().then(setConcepts).catch((e) => setErr(String(e))).finally(() => setConceptsLoaded(true));
    api.health().then((health) => setLlmAvailable(health.llm)).catch(() => setLlmAvailable(false));
  }, []);

  const conceptNames = useMemo(() => new Map(concepts.map((item) => [item.id, item.name])), [concepts]);
  const starterConcepts = useMemo(() => course
    ? [...new Set([...course.concept_ids, ...course.assignments.flatMap((assignment) => assignment.concept_ids)])]
    : [], [course]);
  const extract = async () => {
    if (!semester.trim() || (!file && !url.trim())) return;
    setBusy(true); setErr("");
    try {
      const draft = await previewCourse(file, semester.trim(), url);
      setCourse(draft);
      setStarterConceptIds([...new Set([...draft.concept_ids, ...draft.assignments.flatMap((assignment) => assignment.concept_ids)])].slice(0, 3));
      setPhase("review");
    } catch (e) { setErr(String(e)); }
    finally { setBusy(false); }
  };

  const updateCourse = (patch: Partial<Course>) => setCourse((current) => current ? { ...current, ...patch } : current);
  const updateAssignment = (index: number, patch: Partial<Assignment>) => {
    if (!course) return;
    const assignments = [...course.assignments];
    assignments[index] = { ...assignments[index], ...patch };
    updateCourse({ assignments });
    const valid = new Set([...course.concept_ids, ...assignments.flatMap((assignment) => assignment.concept_ids)]);
    setStarterConceptIds((current) => current.filter((id) => valid.has(id)));
  };

  const updateCourseConcepts = (concept_ids: string[]) => {
    updateCourse({ concept_ids });
    const valid = new Set([...concept_ids, ...course!.assignments.flatMap((assignment) => assignment.concept_ids)]);
    setStarterConceptIds((current) => current.filter((id) => valid.has(id)));
  };

  const updateAssignments = (assignments: Assignment[]) => {
    updateCourse({ assignments });
    const valid = new Set([...course!.concept_ids, ...assignments.flatMap((assignment) => assignment.concept_ids)]);
    setStarterConceptIds((current) => current.filter((id) => valid.has(id)));
  };

  const toggleStarterConcept = (id: string) => {
    setStarterConceptIds((current) => current.includes(id)
      ? current.filter((value) => value !== id)
      : current.length < 3 ? [...current, id] : current);
  };

  const save = async () => {
    if (!course) return;
    setBusy(true); setErr("");
    try {
      const saved = await confirmCourse(course);
      setCourse(saved);
      let generated = 0;
      const cardErrors: string[] = [];
      for (const id of starterConceptIds) {
        try { generated += await generateStarterCards(id); }
        catch (e) { cardErrors.push(String(e)); }
      }
      setCardCount(generated);
      setPlanSummary(await loadPlanSummary().catch(() => null));
      if (cardErrors.length) setErr("Course saved, but some starter cards could not be created: " + cardErrors.join("; "));
      setPhase("done");
    } catch (e) { setErr(String(e)); }
    finally { setBusy(false); }
  };

  if (phase === "source") return (
    <div className="panel course-setup">
      <h2>Add a course</h2>
      <p className="muted">Upload a syllabus, course PDF, or Moodle backup export. Your file is used to prepare a draft; nothing is added until you review and confirm it.</p>
      <p><label>Semester<br /><input value={semester} onChange={(e) => setSemester(e.target.value)} placeholder="e.g. Winter 2026/27" /></label></p>
      <p><label>Course file (PDF, text, HTML, or Moodle .mbz export)<br />
        <input type="file" accept=".pdf,.txt,.md,.html,.htm,.mbz,.zip,.xml" onChange={(e) => { setFile(e.target.files?.[0] ?? null); setUrl(""); }} />
      </label></p>
      <details><summary>Or use a public course page URL</summary>
        <p><input type="url" value={url} onChange={(e) => { setUrl(e.target.value); if (e.target.value.trim()) setFile(null); }} placeholder="https://…" /></p>
      </details>
      {!llmAvailable && <p className="small muted">Offline mode: the draft uses text and date patterns from the file. You can edit every field before saving.</p>}
      {err && <p className="small" style={{ color: "var(--warn)" }}>{err}</p>}
      <p><button disabled={busy || !conceptsLoaded || !semester.trim() || (!file && !url.trim())} onClick={extract}>
        {busy ? "Reading course material…" : !conceptsLoaded ? "Loading concept map…" : "Prepare course draft"}
      </button></p>
    </div>
  );

  if (phase === "done" && course) return (
    <div className="panel course-setup">
      <h2>{course.title} added</h2>
      <p>{course.assignments.length} assignments were added. {cardCount} starter cards were created for {starterConceptIds.length} concepts.</p>
      {planSummary && <p className="muted">The planner includes {planSummary.assignments} deadline-linked assignments; {planSummary.scheduledToday} items are scheduled today.</p>}
      {err && <p className="small" style={{ color: "var(--warn)" }}>{err}</p>}
      <p>
        <button onClick={() => navigate("planner")}>Open study plan</button>{" "}
        <button className="ghost" onClick={() => { setCourse(null); setPhase("source"); }}>Add another course</button>
      </p>
    </div>
  );

  if (!course) return <div className="panel">Loading course draft…</div>;
  return (
    <div className="panel course-setup">
      <h2>Review course draft</h2>
      <p className="muted">Check the extracted topics, assignments, and dates. Select the matching graph concepts, then confirm to add this course and build its first study plan.</p>
      <p><label>Course name<br /><input value={course.title} onChange={(e) => updateCourse({ title: e.target.value })} /></label></p>
      <p><label>Semester<br /><input value={course.semester} onChange={(e) => updateCourse({ semester: e.target.value })} /></label></p>
      <p><label>Course description<br /><textarea rows={3} value={course.description} onChange={(e) => updateCourse({ description: e.target.value })} /></label></p>
      <ConceptPicker concepts={concepts} selected={course.concept_ids} label="Course topics · select matching concepts" onChange={updateCourseConcepts} />

      <h3>Assignments and due dates</h3>
      {!course.assignments.length && <p className="muted">No assignments were found. Add them here so the planner can include their deadlines.</p>}
      {course.assignments.map((assignment, index) => (
        <section className="course-assignment panel" key={assignment.id}>
          <div className="course-assignment-head">
            <label>Assignment title<br /><input value={assignment.title} onChange={(e) => updateAssignment(index, { title: e.target.value })} /></label>
            <label>Due date<br /><input type="date" value={assignment.due ?? ""} onChange={(e) => updateAssignment(index, { due: e.target.value || null })} /></label>
            <button className="ghost" onClick={() => updateAssignments(course.assignments.filter((_, i) => i !== index))}>Remove</button>
          </div>
          <label>Description<br /><textarea rows={2} value={assignment.description} onChange={(e) => updateAssignment(index, { description: e.target.value })} /></label>
          <ConceptPicker concepts={concepts} selected={assignment.concept_ids} label="Topics for this assignment" onChange={(concept_ids) => updateAssignment(index, { concept_ids })} />
        </section>
      ))}
      <p><button className="ghost" onClick={() => updateAssignments([...course.assignments, emptyAssignment(course.id, course.assignments.length)])}>Add assignment</button></p>

      <h3>Starter cards</h3>
      <p className="small muted">Choose up to three concepts for the first 12 review cards. You can add more later.</p>
      <div className="course-card-topics">
        {starterConcepts.map((id) => (
          <label key={id}><input type="checkbox" checked={starterConceptIds.includes(id)} disabled={!starterConceptIds.includes(id) && starterConceptIds.length >= 3}
            onChange={() => toggleStarterConcept(id)} /> {conceptNames.get(id) ?? id}</label>
        ))}
        {!starterConcepts.length && <p className="small muted">Select course or assignment topics above to choose starter cards.</p>}
      </div>
      {err && <p className="small" style={{ color: "var(--warn)" }}>{err}</p>}
      <p>
        <button disabled={busy || !course.title.trim() || !course.semester.trim()} onClick={save}>{busy ? "Adding course and building plan…" : "Confirm course and create plan"}</button>{" "}
        <button className="ghost" disabled={busy} onClick={() => setPhase("source")}>Back</button>
      </p>
    </div>
  );
}

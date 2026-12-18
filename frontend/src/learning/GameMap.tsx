// Owner: B. Placeholder world map: courses = regions, gaps = quests. TODO(B): pixel-art tiles + sprites (frontend/public/sprites).
import { useEffect, useState } from "react";
import { api } from "../shared/api";
import type { Course, GraphView } from "../shared/types";
import type { ScreenProps } from "../shared/screen";

export default function GameMap({ navigate }: ScreenProps) {
  const [courses, setCourses] = useState<Course[]>([]);
  const [view, setView] = useState<GraphView | null>(null);
  useEffect(() => { api.courses().then(setCourses); api.graphView().then(setView); }, []);
  const gaps = view?.statuses.filter((s) => s.state === "gap") ?? [];
  const names = Object.fromEntries(view?.graph.concepts.map((c) => [c.id, c.name]) ?? []);
  return (
    <div>
      {courses.map((c) => (
        <div className="panel" key={c.id}>
          <h3>🏰 {c.title}</h3>
          {c.assignments.map((a) => (
            <div key={a.id}>⚔ {a.title} <span className="muted">due {a.due}</span></div>
          ))}
        </div>
      ))}
      <div className="panel">
        <h3 style={{ color: "var(--gap)" }}>Side quests: knowledge gaps ({gaps.length})</h3>
        {gaps.slice(0, 8).map((g) => <div key={g.concept_id}>? {names[g.concept_id]}</div>)}
        <p><button onClick={() => navigate("interview")}>Start interview</button></p>
      </div>
    </div>
  );
}

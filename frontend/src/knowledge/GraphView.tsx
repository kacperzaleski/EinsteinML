// Owner: A. Placeholder: lists concepts by state. TODO(A): real directed graph view (Cytoscape / react-force-graph).
import { useEffect, useState } from "react";
import { api } from "../shared/api";
import type { GraphView as GV, ConceptState } from "../shared/types";
import type { ScreenProps } from "../shared/screen";

const COLOR: Record<ConceptState, string> = {
  mastered: "var(--good)", learning: "var(--learn)", in_course: "var(--accent)", gap: "var(--gap)", unknown: "var(--muted)",
};

export default function GraphView(_: ScreenProps) {
  const [view, setView] = useState<GV | null>(null);
  const [err, setErr] = useState("");
  useEffect(() => { api.graphView().then(setView).catch((e) => setErr(String(e))); }, []);
  if (err) return <div className="panel">{err}</div>;
  if (!view) return <div className="panel">loading…</div>;
  const names = Object.fromEntries(view.graph.concepts.map((c) => [c.id, c.name]));
  const order: ConceptState[] = ["gap", "in_course", "learning", "mastered", "unknown"];
  return (
    <div>
      {order.map((state) => {
        const items = view.statuses.filter((s) => s.state === state);
        if (!items.length) return null;
        return (
          <div className="panel" key={state}>
            <h3 style={{ color: COLOR[state] }}>{state} ({items.length})</h3>
            {items.map((s) => (
              <div key={s.concept_id}>
                ■ {names[s.concept_id]}
                {s.needed_for.length > 0 && <span className="muted"> → needed for {s.needed_for.map((id) => names[id]).join(", ")}</span>}
              </div>
            ))}
          </div>
        );
      })}
    </div>
  );
}

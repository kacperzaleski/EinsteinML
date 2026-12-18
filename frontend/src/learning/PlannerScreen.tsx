// Owner: B. Study planner: today's quests, deadlines by urgency, 2-week load, and the knobs
// (time per day, buffer before deadlines, new concepts per day) that keep it from overwhelming.
import { useCallback, useEffect, useState } from "react";
import { api } from "../shared/api";
import type { ScreenProps } from "../shared/screen";
import { STATUS, fmtMin, planApi, type Plan, type PlanItem, type PlanSettings } from "./plan";
import "./game.css";
import Mentor from "./Mentor";

const WEEKDAYS = ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"];
const KIND_ICON = { review: "🔁", learn: "📖", work: "⚒" };

export default function PlannerScreen({ navigate }: ScreenProps) {
  const [plan, setPlan] = useState<Plan | null>(null);
  const [names, setNames] = useState<Record<string, string>>({});
  const [err, setErr] = useState("");
  const load = useCallback(() => { planApi.plan().then(setPlan).catch((e) => setErr(String(e))); }, []);
  useEffect(() => {
    load();
    api.graphView().then((v) => setNames(Object.fromEntries(v.graph.concepts.map((c) => [c.id, c.name]))));
  }, [load]);
  if (err) return <div className="panel">{err}</div>;
  if (!plan) return <div className="panel">planning…</div>;

  const s = plan.settings;
  const save = async (patch: Partial<PlanSettings>) => { await planApi.saveSettings({ ...s, ...patch }); load(); };
  const act = (i: PlanItem) => {
    if (i.kind === "review") navigate("quiz");
    else if (i.kind === "learn") navigate("interview", { conceptId: i.concept_id ?? undefined });
    else navigate("tutor", { assignmentId: i.assignment_id ?? undefined });
  };
  const logWork = async (i: PlanItem) => { await planApi.updateAssignment(i.assignment_id!, { add_minutes: i.minutes }); load(); };
  const today = plan.days[0]?.date === plan.today ? plan.days[0] : null;
  const asgTitle = Object.fromEntries(plan.assignments.map((a) => [a.id, a.title]));
  const maxLoad = Math.max(...plan.days.slice(0, 14).map((d) => d.capacity), 1);

  return (
    <div className="planner">
      <Mentor screen="planner" navigate={navigate} />
      <div className="panel settings">
        <label>Time per day <input type="range" min={15} max={300} step={15} value={s.daily_minutes}
          onChange={(e) => save({ daily_minutes: +e.target.value })} /> <b>{fmtMin(s.daily_minutes)}</b></label>
        <label>Buffer before deadlines <input type="range" min={0} max={7} value={s.buffer_days}
          onChange={(e) => save({ buffer_days: +e.target.value })} /> <b>{s.buffer_days}d</b></label>
        <label>New concepts / day <input type="range" min={1} max={6} value={s.max_new_concepts}
          onChange={(e) => save({ max_new_concepts: +e.target.value })} /> <b>{s.max_new_concepts}</b></label>
        <span>
          {WEEKDAYS.map((w, i) => (
            <button key={w} className={s.study_weekdays.includes(i) ? "" : "ghost"} style={{ padding: "4px 6px", marginRight: 2 }}
              onClick={() => save({ study_weekdays: s.study_weekdays.includes(i) ? s.study_weekdays.filter((d) => d !== i) : [...s.study_weekdays, i].sort() })}>
              {w}
            </button>
          ))}
        </span>
      </div>

      {(plan.warnings.length > 0 || plan.rescue) && (
        <div className="panel" style={{ borderColor: "var(--gap)" }}>
          {plan.warnings.map((w) => <p key={w} style={{ color: "var(--warn)" }}>⚠ {w}</p>)}
          {plan.rescue && (plan.rescue.possible ? (
            <p>
              Fix: {plan.rescue.daily_minutes !== s.daily_minutes && <>study <b>{fmtMin(plan.rescue.daily_minutes)}/day</b></>}
              {plan.rescue.daily_minutes !== s.daily_minutes && plan.rescue.max_new_concepts !== s.max_new_concepts && " and "}
              {plan.rescue.max_new_concepts !== s.max_new_concepts && <>allow <b>{plan.rescue.max_new_concepts} new concepts/day</b></>}
              {" "}<button onClick={() => save({ daily_minutes: plan.rescue!.daily_minutes, max_new_concepts: plan.rescue!.max_new_concepts })}>Apply</button>
            </p>
          ) : (
            <p>No sane schedule fits every deadline. Triage: shrink the buffer, lower estimates, or ask for an extension on the latest at-risk one.</p>
          ))}
        </div>
      )}

      <div className="planner-grid">
        <div className="panel">
          <h3>Today's quests {today && <span className="muted">· {fmtMin(today.load)} / {fmtMin(today.capacity)}</span>}</h3>
          {!today && <p className="muted">Rest day. 🏕</p>}
          {today?.items.length === 0 && <p className="muted">Nothing due. Explore the map or rest.</p>}
          {today?.items.map((i, n) => (
            <div key={n} className="quest-row">
              <span>{KIND_ICON[i.kind]} {i.kind === "learn" && i.concept_id ? `Learn ${names[i.concept_id] ?? i.concept_id}` : i.title}
                <span className="muted small"> · {fmtMin(i.minutes)}{i.assignment_id && i.kind === "learn" ? ` · for ${asgTitle[i.assignment_id]}` : ""}</span></span>
              <span>
                <button onClick={() => act(i)}>{i.kind === "review" ? "Quiz" : i.kind === "learn" ? "Interview" : "Tutor"}</button>
                {i.kind === "work" && <button className="ghost" onClick={() => logWork(i)}>Log {fmtMin(i.minutes)}</button>}
              </span>
            </div>
          ))}
          <p className="small muted">Learn quests finish when you pass the interview (or the quiz) for that concept.</p>
        </div>

        <div className="panel">
          <h3>Deadlines, most urgent first</h3>
          {plan.assignments.map((a) => (
            <div key={a.id} className="deadline" style={{ borderColor: STATUS[a.status].color }}>
              <div><b>{a.title}</b> <span style={{ color: STATUS[a.status].color }}>· {STATUS[a.status].label}</span></div>
              <div className="small muted">
                due {a.due} ({a.days_left}d) · aim {a.target}{a.finish ? ` · done by ${a.finish}` : ""} · {fmtMin(a.remaining_minutes)} left
                {a.learn_concepts.length > 0 && ` · learn first: ${a.learn_concepts.map((c) => names[c] ?? c).join(", ")}`}
              </div>
              {a.status !== "done" && (
                <div className="small">
                  estimate <input type="number" min={15} step={15} style={{ width: 70 }} defaultValue={undefined}
                    placeholder="min" onBlur={async (e) => { if (+e.target.value) { await planApi.updateAssignment(a.id, { estimate_minutes: +e.target.value }); load(); } }} />{" "}
                  <button className="ghost" onClick={async () => { await planApi.updateAssignment(a.id, { done: true }); load(); }}>Handed in ✓</button>
                </div>
              )}
            </div>
          ))}
        </div>
      </div>

      <div className="panel">
        <h3>Next two weeks</h3>
        <div className="week">
          {plan.days.slice(0, 14).map((d) => (
            <div key={d.date} className="day" title={d.items.map((i) => `${i.title} (${fmtMin(i.minutes)})`).join("\n")}>
              <div className="bar" style={{ height: 120 }}>
                {d.items.map((i, n) => (
                  <div key={n} className={`seg ${i.kind}`} style={{ height: `${(100 * i.minutes) / maxLoad}%` }} />
                ))}
                <div className="cap" style={{ bottom: `${(100 * d.capacity) / maxLoad}%` }} />
              </div>
              <div className="small muted">{WEEKDAYS[(new Date(d.date).getDay() + 6) % 7]} {d.date.slice(8)}</div>
            </div>
          ))}
        </div>
        <p className="small muted"><span className="dot review" /> review <span className="dot learn" /> learn <span className="dot work" /> assignment work · line = daily budget</p>
      </div>
    </div>
  );
}

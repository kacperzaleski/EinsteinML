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
const DAILY_GOALS = [30, 60, 90, 120];

export default function PlannerScreen({ navigate }: ScreenProps) {
  const [plan, setPlan] = useState<Plan | null>(null);
  const [names, setNames] = useState<Record<string, string>>({});
  const [err, setErr] = useState("");
  const [settingsErr, setSettingsErr] = useState("");
  const [savingSettings, setSavingSettings] = useState(false);
  const load = useCallback(async () => {
    try { setPlan(await planApi.plan()); } catch (e) { setErr(String(e)); }
  }, []);
  useEffect(() => {
    load();
    api.graphView().then((v) => setNames(Object.fromEntries(v.graph.concepts.map((c) => [c.id, c.name]))));
  }, [load]);
  if (err) return <div className="panel">{err}</div>;
  if (!plan) return <div className="panel">planning…</div>;

  const s = plan.settings;
  const save = async (patch: Partial<PlanSettings>) => {
    setSavingSettings(true); setSettingsErr("");
    try { await planApi.saveSettings({ ...s, ...patch }); await load(); }
    catch (e) { setSettingsErr(String(e)); }
    finally { setSavingSettings(false); }
  };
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
        <section className="daily-goal">
          <div className="goal-heading">
            <div><span className="setting-kicker">DAILY LEARNING GOAL</span><h3>{fmtMin(s.daily_minutes)} a day</h3></div>
            <div className="goal-stepper" aria-label="Adjust daily study time">
              <button className="ghost" disabled={savingSettings || s.daily_minutes <= 15}
                aria-label="Decrease daily study time by 15 minutes"
                onClick={() => save({ daily_minutes: Math.max(15, s.daily_minutes - 15) })}>−</button>
              <button className="ghost" disabled={savingSettings || s.daily_minutes >= 600}
                aria-label="Increase daily study time by 15 minutes"
                onClick={() => save({ daily_minutes: Math.min(600, s.daily_minutes + 15) })}>+</button>
            </div>
          </div>
          <div className="goal-presets" aria-label="Daily study time presets">
            {DAILY_GOALS.map((minutes) => (
              <button key={minutes} className={s.daily_minutes === minutes ? "" : "ghost"}
                disabled={savingSettings} aria-pressed={s.daily_minutes === minutes}
                onClick={() => save({ daily_minutes: minutes })}>{fmtMin(minutes)}</button>
            ))}
          </div>
        </section>

        <div className="setting-row">
          <div><b>New concepts</b><div className="small muted">Maximum each day</div></div>
          <div className="setting-stepper">
            <button className="ghost" disabled={savingSettings || s.max_new_concepts <= 1}
              aria-label="Fewer new concepts per day"
              onClick={() => save({ max_new_concepts: Math.max(1, s.max_new_concepts - 1) })}>−</button>
            <strong>{s.max_new_concepts}</strong>
            <button className="ghost" disabled={savingSettings || s.max_new_concepts >= 8}
              aria-label="More new concepts per day"
              onClick={() => save({ max_new_concepts: Math.min(8, s.max_new_concepts + 1) })}>+</button>
          </div>
        </div>

        <div className="setting-row">
          <div><b>Deadline buffer</b><div className="small muted">Days before each deadline</div></div>
          <div className="setting-stepper">
            <button className="ghost" disabled={savingSettings || s.buffer_days <= 0}
              aria-label="Decrease deadline buffer"
              onClick={() => save({ buffer_days: Math.max(0, s.buffer_days - 1) })}>−</button>
            <strong>{s.buffer_days}d</strong>
            <button className="ghost" disabled={savingSettings || s.buffer_days >= 14}
              aria-label="Increase deadline buffer"
              onClick={() => save({ buffer_days: Math.min(14, s.buffer_days + 1) })}>+</button>
          </div>
        </div>

        <div className="study-days">
          <span className="small muted">Study days</span>
          {WEEKDAYS.map((w, i) => (
            <button key={w} className={s.study_weekdays.includes(i) ? "" : "ghost"} disabled={savingSettings}
              aria-pressed={s.study_weekdays.includes(i)}
              onClick={() => save({ study_weekdays: s.study_weekdays.includes(i) ? s.study_weekdays.filter((d) => d !== i) : [...s.study_weekdays, i].sort() })}>
              {w}
            </button>
          ))}
        </div>
      </div>
      {settingsErr && <p className="small" style={{ color: "var(--warn)" }}>{settingsErr}</p>}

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

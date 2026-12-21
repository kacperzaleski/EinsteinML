// Owner: B. Character creation and the Academy (switch specialization any time, progress is kept).
// Set a practical AI focus and teaching profile; the selected track also configures the game map.
import { useEffect, useState } from "react";
import { api } from "../shared/api";
import type { StudyLevel } from "../shared/types";
import { rpgApi, type ClassesResponse, type HeroClass, type Profile } from "./rpg";
import { Sprite, heroSprite } from "./sprites";
import { theme } from "./world";
import MoodleConnect from "./MoodleConnect";

const EXPERIENCE = [
  { id: "new", label: "I'm new to AI", detail: "I'm starting with the basic ideas and vocabulary." },
  { id: "coursework", label: "I've studied the fundamentals", detail: "I've taken classes or worked through ML basics." },
  { id: "projects", label: "I've built AI projects", detail: "I've trained models or used AI in real projects." },
  { id: "research", label: "I work or do research in AI", detail: "I want to deepen or specialize my existing experience." },
];

const GOALS = [
  { classId: "sage", title: "Master the math underneath: analysis, numerics, statistics" },
  { classId: "neuromancer", title: "Understand deep learning and neural networks" },
  { classId: "seer", title: "Use AI for simulations: fluids, particles, equations" },
  { classId: "summoner", title: "Reason with logic: proofs, model checking, symbolic AI" },
  { classId: "alchemist", title: "Apply AI to biology, health, or medicine" },
  { classId: "artificer", title: "Put AI into sensors, devices and machines" },
];

export default function HeroCreate({ onCreated, onMoodleImported, current }: { onCreated: (p: Profile) => void; onMoodleImported: () => void; current?: Profile }) {
  const [data, setData] = useState<ClassesResponse | null>(null);
  const [names, setNames] = useState<Record<string, string>>({});
  const [mode, setMode] = useState<"pick" | "quiz">(current?.character ? "pick" : "quiz");
  const [step, setStep] = useState(0);
  const [experience, setExperience] = useState("");
  const [goal, setGoal] = useState("");
  const [goalNote, setGoalNote] = useState("");
  const [profileInterests, setProfileInterests] = useState<string[]>([]);
  const [profileReady, setProfileReady] = useState(false);
  const [updateOnboarding, setUpdateOnboarding] = useState(false);
  const [chosen, setChosen] = useState<string>(current?.character?.class_id ?? "");
  const [spec, setSpec] = useState<string>(current?.character?.spec_id ?? "");
  const [name, setName] = useState(current?.character?.name ?? "");
  const [level, setLevel] = useState<StudyLevel>("bachelor");
  const [saving, setSaving] = useState(false);
  const [err, setErr] = useState("");
  const [saveErr, setSaveErr] = useState("");
  useEffect(() => {
    rpgApi.classes().then(setData).catch((e) => setErr(String(e)));
    api.studyProfile().then((p) => { setLevel(p.level); setProfileInterests(p.interests); }).catch(() => {}).finally(() => setProfileReady(true));
    api.graphView().then((v) => setNames(Object.fromEntries(v.graph.concepts.map((c) => [c.id, c.name])))).catch(() => {});
  }, []);
  if (err) return <div className="panel">{err}</div>;
  if (!data) return <div className="panel">loading…</div>;

  const existing = !!current?.character;
  const cls = data.classes.find((c) => c.id === chosen);
  const pickClass = (id: string) => { setChosen(id); setSpec(data.classes.find((c) => c.id === id)!.specs[0].id); };
  const answerExperience = (id: string) => {
    setExperience(id);
    setStep(1);
  };
  const answerGoal = (classId: string) => {
    setGoal(classId);
    pickClass(classId);
  };
  const submit = async () => {
    const goalTitle = GOALS.find((g) => g.classId === goal)?.title;
    const experienceTitle = EXPERIENCE.find((x) => x.id === experience)?.label;
    const interests = updateOnboarding
      ? [experienceTitle && `Current AI experience: ${experienceTitle}`, goalTitle && `AI goal: ${goalTitle}`, goalNote.trim()]
        .filter((x): x is string => !!x)
      : profileInterests;
    setSaving(true);
    setSaveErr("");
    try {
      await api.setStudyProfile({ level, interests }); // personalize teaching around experience and goals
      // Same class: only the specialization changes. Progress is derived from what you learned.
      if (existing && current!.character!.class_id === chosen && current!.character!.name === name) onCreated(await rpgApi.setSpec(spec));
      else onCreated(await rpgApi.createCharacter(name, chosen, spec));
    } catch (e) {
      setSaveErr(String(e));
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="panel hero-create">
      <h2>{existing ? "Learning profile" : "Set up your learning profile"}</h2>
      <p className="muted">
        {existing ? "Update your AI focus and teaching preferences any time."
          : "Tell us what you know so far and what you want to do next. We’ll suggest an AI focus and tailor explanations to your starting point."}
      </p>
      <MoodleConnect onImported={onMoodleImported} />
      <div className="tabs">
        <button className={mode === "pick" ? "" : "ghost"} onClick={() => setMode("pick")}>AI tracks</button>
        <button className={mode === "quiz" ? "" : "ghost"} onClick={() => { setStep(0); setMode("quiz"); }}>Find my AI focus</button>
      </div>

      {mode === "quiz" ? (
        <div>
          {step === 0 ? (
            <>
              <p className="muted">1 / 2 · Your starting point</p>
              <h3>Where are you with AI today?</h3>
              {EXPERIENCE.map((item) => (
                <p key={item.id}><button className="ghost answer" onClick={() => answerExperience(item.id)}>
                  <b>{item.label}</b><br /><span className="small muted">{item.detail}</span>
                </button></p>
              ))}
            </>
          ) : (
            <>
              <p className="muted">2 / 2 · Your direction</p>
              <h3>What would you like to learn or build?</h3>
              {GOALS.map((item) => (
                <p key={item.classId}><button className={`${goal === item.classId ? "chosen" : "ghost"} answer`}
                  onClick={() => answerGoal(item.classId)}>{item.title}</button></p>
              ))}
              <label className="small">Anything specific you want to work toward?
                <textarea rows={2} style={{ width: "100%", marginTop: 6 }} value={goalNote}
                  onChange={(e) => setGoalNote(e.target.value)} placeholder="Optional: describe a project, role, or topic" />
              </label>
              <p>
                <button disabled={!experience || !goal} onClick={() => { setUpdateOnboarding(true); setMode("pick"); }}>Use this direction</button>{" "}
                <button className="ghost" onClick={() => setStep(0)}>Back to experience</button>
              </p>
            </>
          )}
        </div>
      ) : (
        <>
          <div className="class-strip">
            {data.classes.map((c: HeroClass) => (
              <button key={c.id} className={`class-tile ${chosen === c.id ? "chosen" : "ghost"}`} onClick={() => pickClass(c.id)}>
                <Sprite {...heroSprite(c.id)} size={64} />
                <b>{c.name}</b>
                <span className="small">{c.track}</span>
              </button>
            ))}
          </div>

          {cls && (
            <div className="class-sheet">
              <div className="sheet-portrait"><Sprite {...heroSprite(cls.id)} size={128} /></div>
              <div>
                <h3>{cls.name} <span className="muted small">· {cls.track}</span></h3>
                <p>{cls.description}</p>
                <p className="small"><b>Role:</b> {cls.role}</p>
                <p className="small"><b>Weapon:</b> {cls.weapon} · <b>Main stat:</b> {data.stat_names[cls.main_stat]} ·{" "}
                  <b>Home:</b> {[...new Set(cls.focus_domains.map((d) => theme(d).name))].join(", ")}</p>

                <h4>Specialization</h4>
                <div className="spec-grid">
                  {cls.specs.map((sp) => (
                    <button key={sp.id} className={`spec-card ${spec === sp.id ? "chosen" : "ghost"}`} onClick={() => setSpec(sp.id)}>
                      <b>{sp.name}</b>
                      <span className="small">{sp.focus}</span>
                      <span className="small muted">{sp.perk}</span>
                      <span className="small muted">{(sp.course_names.length ? sp.course_names : sp.concept_ids.map((c) => names[c] ?? c)).join(" · ")}</span>
                    </button>
                  ))}
                </div>

                <h4>Talents</h4>
                <div className="talent-track">
                  {cls.talents.map((t) => {
                    const on = existing && current!.character!.class_id === cls.id && current!.talents_unlocked.includes(t.id);
                    return (
                      <div key={t.id} className={`talent ${on ? "on" : ""}`}>
                        <span className="lv">Lv {t.level}</span>
                        <b>{t.name}</b>
                        <span className="small">{t.description}</span>
                      </div>
                    );
                  })}
                </div>
              </div>
            </div>
          )}

          <p>
            <input placeholder="Hero name" maxLength={24} value={name} onChange={(e) => setName(e.target.value)} />{" "}
            <select value={level} onChange={(e) => setLevel(e.target.value as StudyLevel)} title="Set the level of technical depth">
              <option value="bachelor">Start with foundations</option>
              <option value="master">Assume ML background</option>
            </select>{" "}
            <button disabled={!chosen || !spec || !name.trim() || !profileReady || saving} onClick={submit}>
              {saving ? "Saving…" : existing ? "Save profile" : "Start learning"}
            </button>
          </p>
          {saveErr && <p className="small" style={{ color: "var(--warn)" }}>{saveErr}</p>}
        </>
      )}
    </div>
  );
}

// Owner: B. Character creation and the Academy (switch specialization any time, progress is kept).
// Pick a class directly or take the personality quiz; each class shows its role, weapon,
// two specializations and the talent track that unlocks with levels.
import { useEffect, useState } from "react";
import { api } from "../shared/api";
import type { StudyLevel } from "../shared/types";
import { rpgApi, type ClassesResponse, type HeroClass, type Profile } from "./rpg";
import { Sprite, heroSprite } from "./sprites";
import { theme } from "./world";

export default function HeroCreate({ onCreated, current }: { onCreated: (p: Profile) => void; current?: Profile }) {
  const [data, setData] = useState<ClassesResponse | null>(null);
  const [names, setNames] = useState<Record<string, string>>({});
  const [mode, setMode] = useState<"pick" | "quiz">("pick");
  const [step, setStep] = useState(0);
  const [tally, setTally] = useState<Record<string, number>>({});
  const [chosen, setChosen] = useState<string>(current?.character?.class_id ?? "");
  const [spec, setSpec] = useState<string>(current?.character?.spec_id ?? "");
  const [name, setName] = useState(current?.character?.name ?? "");
  const [level, setLevel] = useState<StudyLevel>("master");
  const [err, setErr] = useState("");
  useEffect(() => {
    rpgApi.classes().then(setData).catch((e) => setErr(String(e)));
    api.studyProfile().then((p) => setLevel(p.level)).catch(() => {});
    api.graphView().then((v) => setNames(Object.fromEntries(v.graph.concepts.map((c) => [c.id, c.name])))).catch(() => {});
  }, []);
  if (err) return <div className="panel">{err}</div>;
  if (!data) return <div className="panel">loading…</div>;

  const existing = !!current?.character;
  const cls = data.classes.find((c) => c.id === chosen);
  const pickClass = (id: string) => { setChosen(id); setSpec(data.classes.find((c) => c.id === id)!.specs[0].id); };
  const answer = (classId: string) => {
    const next = { ...tally, [classId]: (tally[classId] ?? 0) + 1 };
    setTally(next);
    if (step + 1 < data.quiz.length) setStep(step + 1);
    else {
      const best = Math.max(...Object.values(next)); // ties: earliest-listed class
      pickClass(data.classes.find((c) => next[c.id] === best)!.id);
      setMode("pick");
    }
  };
  const submit = async () => {
    await api.setStudyProfile({ level, interests: [] }).catch(() => {}); // Einstein teaches and grades at this level
    // Same class: only the specialization changes (the Academy). New class: a new character sheet; progress is derived
    // from what you learned, so XP and items carry over either way.
    if (existing && current!.character!.class_id === chosen && current!.character!.name === name) onCreated(await rpgApi.setSpec(spec));
    else onCreated(await rpgApi.createCharacter(name, chosen, spec));
  };

  return (
    <div className="panel hero-create">
      <h2>{existing ? "The Academy" : "Choose your path"}</h2>
      <p className="muted">
        {existing ? "Switch specialization any time; your XP and treasures stay with you."
          : "Your class sets your home regions and talents. You can switch specialization later at the Academy."}
      </p>
      <div className="tabs">
        <button className={mode === "pick" ? "" : "ghost"} onClick={() => setMode("pick")}>Classes</button>
        <button className={mode === "quiz" ? "" : "ghost"} onClick={() => { setTally({}); setStep(0); setMode("quiz"); }}>Personality quiz</button>
      </div>

      {mode === "quiz" ? (
        <div>
          <p className="muted">Question {step + 1} / {data.quiz.length}</p>
          <h3>{data.quiz[step].question}</h3>
          {data.quiz[step].answers.map((a) => (
            <p key={a.class_id}><button className="ghost answer" onClick={() => answer(a.class_id)}>{a.text}</button></p>
          ))}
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
                  <b>Home:</b> {cls.focus_domains.map((d) => theme(d).name).join(", ")}</p>

                <h4>Specialization</h4>
                <div className="spec-grid">
                  {cls.specs.map((sp) => (
                    <button key={sp.id} className={`spec-card ${spec === sp.id ? "chosen" : "ghost"}`} onClick={() => setSpec(sp.id)}>
                      <b>{sp.name}</b>
                      <span className="small">{sp.focus}</span>
                      <span className="small muted">“{sp.perk}”</span>
                      <span className="small muted">{sp.concept_ids.map((c) => names[c] ?? c).join(" · ")}</span>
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
            <select value={level} onChange={(e) => setLevel(e.target.value as StudyLevel)} title="Einstein adapts how he teaches and grades">
              <option value="bachelor">Bachelor apprentice</option>
              <option value="master">Master's apprentice</option>
            </select>{" "}
            <button disabled={!chosen || !spec || !name.trim()} onClick={submit}>{existing ? "Save" : "Begin the journey"}</button>
          </p>
        </>
      )}
    </div>
  );
}

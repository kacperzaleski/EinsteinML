// Owner: B. Pick a class directly, or take a 3-question personality quiz that suggests one.
import { useEffect, useState } from "react";
import { api } from "../shared/api";
import type { StudyLevel } from "../shared/types";
import { rpgApi, type ClassesResponse, type HeroClass, type Profile } from "./rpg";
import { Sprite, heroGrid, heroPalette } from "./sprites";
import { theme } from "./world";

export default function HeroCreate({ onCreated, current }: { onCreated: (p: Profile) => void; current?: Profile }) {
  const [data, setData] = useState<ClassesResponse | null>(null);
  const [mode, setMode] = useState<"pick" | "quiz">("pick");
  const [step, setStep] = useState(0);
  const [tally, setTally] = useState<Record<string, number>>({});
  const [chosen, setChosen] = useState<string>(current?.character?.class_id ?? "");
  const [name, setName] = useState(current?.character?.name ?? "");
  const [err, setErr] = useState("");
  const [level, setLevel] = useState<StudyLevel>("master");
  useEffect(() => { rpgApi.classes().then(setData).catch((e) => setErr(String(e))); }, []);
  useEffect(() => { api.studyProfile().then((p) => setLevel(p.level)).catch(() => {}); }, []);
  if (err) return <div className="panel">{err}</div>;
  if (!data) return <div className="panel">loading…</div>;

  const answer = (classId: string) => {
    const next = { ...tally, [classId]: (tally[classId] ?? 0) + 1 };
    setTally(next);
    if (step + 1 < data.quiz.length) setStep(step + 1);
    else {
      // Ties go to the earliest-listed class with the top score.
      const best = Math.max(...Object.values(next));
      setChosen(data.classes.find((c) => next[c.id] === best)!.id);
      setMode("pick");
    }
  };
  const restartQuiz = () => { setTally({}); setStep(0); setMode("quiz"); };
  const submit = async () => {
    await api.setStudyProfile({ level, interests: [] }).catch(() => {}); // the Grandmaster teaches and grades at this level
    onCreated(await rpgApi.createCharacter(name, chosen));
  };

  return (
    <div className="panel hero-create">
      <h2>Choose your path</h2>
      <p className="muted">Your class sets your home region, your focus quests, and a 1.5× XP bonus there. You can change it later.</p>
      <div className="tabs">
        <button className={mode === "pick" ? "" : "ghost"} onClick={() => setMode("pick")}>Pick a class</button>
        <button className={mode === "quiz" ? "" : "ghost"} onClick={restartQuiz}>Personality quiz</button>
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
          <div className="class-grid">
            {data.classes.map((c: HeroClass) => (
              <button key={c.id} className={`class-card ${chosen === c.id ? "chosen" : "ghost"}`} onClick={() => setChosen(c.id)}>
                <Sprite grid={heroGrid} palette={heroPalette(c.color)} size={40} />
                <b>{c.name}</b>
                <span className="muted">{c.track}</span>
                <span className="small">{c.description}</span>
                <span className="small muted">Home: {c.focus_domains.map((d) => theme(d).name).join(", ")} · +{data.stat_names[c.main_stat]}</span>
              </button>
            ))}
          </div>
          <p>
            <input placeholder="Hero name" maxLength={24} value={name} onChange={(e) => setName(e.target.value)} />{" "}
            <select value={level} onChange={(e) => setLevel(e.target.value as StudyLevel)} title="The Grandmaster adapts how he teaches and grades">
              <option value="bachelor">Bachelor apprentice</option>
              <option value="master">Master's apprentice</option>
            </select>{" "}
            <button disabled={!chosen || !name.trim()} onClick={submit}>Begin the journey</button>
          </p>
        </>
      )}
    </div>
  );
}

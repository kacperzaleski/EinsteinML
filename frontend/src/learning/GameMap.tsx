// Owner: B. The Map screen: hero HUD, zoomable world, quest log / landmark panel, bag.
import { useCallback, useEffect, useMemo, useState } from "react";
import { api } from "../shared/api";
import type { Course, GraphView } from "../shared/types";
import type { ScreenProps } from "../shared/screen";
import { rpgApi, RARITY_COLOR, KIND_ICON, type Item, type Profile, type Stat } from "./rpg";
import { Sprite, heroSprite } from "./sprites";
import WorldMap from "./WorldMap";
import HeroCreate from "./HeroCreate";
import { PARTS, graphPart, partOf, theme, type Part } from "./world";
import "./game.css";
import Mentor from "./Mentor";

const STATE_LABEL = { mastered: "Mastered", learning: "Learning", in_course: "In your courses", gap: "Knowledge gap", unknown: "Unexplored" };

const PART_KEY = "einstein-map-part";
const storedPart = (): Part | null => {
  try { const p = localStorage.getItem(PART_KEY); return PARTS.some((x) => x.id === p) ? (p as Part) : null; } catch { return null; }
};

export default function GameMap({ navigate }: ScreenProps) {
  const [view, setView] = useState<GraphView | null>(null);
  const [profile, setProfile] = useState<Profile | null>(null);
  const [loot, setLoot] = useState<Record<string, Item>>({});
  const [courses, setCourses] = useState<Course[]>([]);
  const [selected, setSelected] = useState<string | null>(null);
  const [focus, setFocus] = useState<{ id: string; n: number } | null>(null);
  const [bag, setBag] = useState(false);
  const [editHero, setEditHero] = useState(false);
  const [err, setErr] = useState("");
  const [peek, setPeek] = useState(false); // look around before creating a hero
  const [part, setPartState] = useState<Part | null>(storedPart); // null until the study level is known
  const setPart = (p: Part) => {
    setPartState(p);
    try { localStorage.setItem(PART_KEY, p); } catch { /* choice lasts for this visit */ }
  };

  const load = useCallback(() => {
    // No choice made yet: show the program that matches the student's study level.
    if (!storedPart()) api.studyProfile().then((s) => setPartState(s.level === "master" ? "ai-msc" : "ai-bsc")).catch(() => setPartState("all"));
    Promise.all([api.graphView(), rpgApi.profile(), rpgApi.items(), api.courses()])
      .then(([v, p, items, cs]) => { setView(v); setProfile(p); setLoot(Object.fromEntries(items.map((i) => [i.concept_id, i]))); setCourses(cs); })
      .catch((e) => setErr(String(e)));
  }, []);
  useEffect(load, [load]);

  const names = useMemo(() => Object.fromEntries(view?.graph.concepts.map((c) => [c.id, c.name]) ?? []), [view]);
  const shown = useMemo<GraphView | null>(() => {
    if (!view || !part) return null;
    const graph = graphPart(view.graph, part);
    const ids = new Set(graph.concepts.map((c) => c.id));
    return { graph, statuses: view.statuses.filter((s) => ids.has(s.concept_id)) };
  }, [view, part]);
  if (err) return <div className="panel">{err}</div>;
  if (!view || !shown || !profile) return <div className="panel">loading the world…</div>;
  if ((!profile.character && !peek) || editHero)
    return (
      <>
        {!profile.character && (
          <div className="panel peek-bar">
            <span>Want to look around first?</span>
            <button onClick={() => { setPeek(true); setEditHero(false); }}>See the map</button>
          </div>
        )}
        <HeroCreate current={profile} onMoodleImported={() => { void load(); }}
          onCreated={(p) => { setProfile(p); setEditHero(false); load(); }} />
        <Mentor screen="map" navigate={navigate} />
      </>
    );

  const cls = profile.hero_class;
  const status = selected ? view.statuses.find((s) => s.concept_id === selected) : null;
  const concept = selected ? view.graph.concepts.find((c) => c.id === selected) : null;
  const owned = new Set(profile.items.map((i) => i.concept_id));
  const assignmentsFor = (cid: string) => courses.flatMap((c) => c.assignments.filter((a) => a.concept_ids.includes(cid)));
  const goTo = (cid: string) => {
    const p = partOf(view.graph.concepts.find((c) => c.id === cid)?.domain ?? "");
    if (part !== "all" && p !== "all" && p !== part) setPart(p); // the place is in the other program
    setSelected(cid); setFocus({ id: cid, n: Date.now() });
  };

  return (
    <div className="game">
      <Mentor key={profile.character?.name ?? "peek"} screen="map" navigate={navigate} />
      {!profile.character || !cls ? (
        <div className="panel peek-bar">
          <span>You're just looking around. Create a hero to collect XP and treasure.</span>
          <button onClick={() => setPeek(false)}>Create your hero</button>
        </div>
      ) : (
      <div className="hud panel">
        <Sprite {...heroSprite(cls.id)} size={48} />
        <div>
          <b>{profile.character.name}</b> <span className="muted">Lv {profile.level} {cls.name}{profile.spec ? ` · ${profile.spec.name}` : ""}</span>
          <div className="small muted">🔥 {profile.streak_days}-day study streak</div>
          <div className="xpbar" title={`${profile.xp_into_level} / ${profile.xp_for_next} XP`}>
            <div style={{ width: `${(100 * profile.xp_into_level) / profile.xp_for_next}%` }} />
          </div>
        </div>
        <div className="stats">
          {(Object.keys(profile.stats) as Stat[]).map((s) => (
            <span key={s} className={s === cls.main_stat ? "main" : ""}>{s} {profile.stats[s]}</span>
          ))}
        </div>
        <div className="talent-pips">
          {cls.talents.map((t) => {
            const on = profile.talents_unlocked.includes(t.id);
            return <span key={t.id} className={on ? "on" : ""} title={`${t.name} (Lv ${t.level}): ${t.description}${on ? "" : " · locked"}`}>{on ? "◆" : "◇"}</span>;
          })}
        </div>
        <button onClick={() => setBag(true)}>Bag ({profile.items.length})</button>
        <button className="ghost" onClick={() => setEditHero(true)}>Academy</button>
      </div>
      )}

      <div className="map-parts" role="group" aria-label="Part of the map">
        <span className="muted small">Show</span>
        {PARTS.map((p) => (
          <button key={p.id} className={part === p.id ? "" : "ghost"} aria-pressed={part === p.id}
            onClick={() => { setSelected(null); setPart(p.id); }}>{p.label}</button>
        ))}
        <span className="muted small">{new Set(shown.graph.concepts.map((c) => c.domain)).size} worlds · {shown.graph.concepts.length} courses</span>
      </div>

      <div className="game-body">
        <WorldMap key={part} view={shown} profile={profile} selected={selected} onSelect={setSelected} focus={focus} />

        <aside className="panel side">
          {status && concept ? (
            <>
              <p className="muted">{theme(concept.domain).name} · {theme(concept.domain).official}</p>
              <h3>{concept.name}</h3>
              {concept.description && <p className="small">{concept.description}</p>}
              <p>{STATE_LABEL[status.state]}{status.mastery != null ? ` · ${Math.round(status.mastery * 100)}%` : ""}</p>
              {status.needed_for.length > 0 && <p className="small muted">Needed for: {status.needed_for.map((id) => names[id]).join(", ")}</p>}
              {loot[concept.id] && (
                <div className="loot" style={{ borderColor: RARITY_COLOR[loot[concept.id].rarity] }}>
                  <span className="small muted">{owned.has(concept.id) ? "Collected" : "Reward on mastery"}</span>
                  <div>{KIND_ICON[loot[concept.id].kind]} <b style={{ color: RARITY_COLOR[loot[concept.id].rarity] }}>{loot[concept.id].name}</b></div>
                  <span className="small muted">{loot[concept.id].rarity} · +{loot[concept.id].stat}</span>
                </div>
              )}
              <p><button onClick={() => navigate("interview", { conceptId: concept.id })}>⚔ Challenge (interview)</button></p>
              {assignmentsFor(concept.id).map((a) => (
                <p key={a.id}><button className="ghost" onClick={() => navigate("tutor", { assignmentId: a.id })}>📜 {a.title}</button></p>
              ))}
            </>
          ) : (
            <>
              <h3>Quest log</h3>
              {profile.quests.length === 0 && <p className="muted">No quests yet. Do a daily quiz or an interview.</p>}
              {profile.quests.map((q, i) => (
                <p key={q}><button className={i < 3 ? "" : "ghost"} onClick={() => goTo(q)}>{i < 3 ? "★ " : ""}{names[q]}</button></p>
              ))}
              <p className="small muted">★ quests come from today's study plan first, then gaps.</p>
              <p><button className="ghost" onClick={() => navigate("planner")}>📅 Study plan</button></p>
              <p><button className="ghost" onClick={() => navigate("quiz")}>Daily quiz</button></p>
            </>
          )}
        </aside>
      </div>

      {bag && (
        <div className="modal" onClick={() => setBag(false)}>
          <div className="panel bag" onClick={(e) => e.stopPropagation()}>
            <h3>Bag · {profile.items.length} / {Object.keys(loot).length} collected</h3>
            {profile.items.length === 0 && <p className="muted">Empty. Master a concept to earn its item.</p>}
            <div className="bag-grid">
              {profile.items.map((i) => (
                <div key={i.id} className="item" style={{ borderColor: RARITY_COLOR[i.rarity] }}>
                  <div>{KIND_ICON[i.kind]} <b style={{ color: RARITY_COLOR[i.rarity] }}>{i.name}</b></div>
                  <div className="small muted">{i.rarity} · +{i.stat} · {names[i.concept_id]}</div>
                  <div className="small">{i.flavor}</div>
                </div>
              ))}
            </div>
            <p><button onClick={() => setBag(false)}>Close</button></p>
          </div>
        </div>
      )}
    </div>
  );
}

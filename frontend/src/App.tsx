// Joint: only register screens here. Screens live in knowledge/ (A) and learning/ (B).
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { api } from "./shared/api";
import type { ScreenParams } from "./shared/screen";
import { planApi, type PlanItem } from "./learning/plan";
import { rpgApi } from "./learning/rpg";
import GraphView from "./knowledge/GraphView";
import GameMap from "./learning/GameMap";
import QuizScreen from "./learning/QuizScreen";
import InterviewScreen from "./learning/InterviewScreen";
import TutorScreen from "./learning/TutorScreen";
import PlannerScreen from "./learning/PlannerScreen";
import AgentPanel from "./learning/AgentPanel";
import CourseSetupScreen from "./learning/CourseSetupScreen";
import EinsteinTour from "./learning/EinsteinTour";
import PathScreen from "./learning/PathScreen";
import Brand from "./learning/Brand";

const SCREENS = {
  path: { label: "Path", el: PathScreen },
  map: { label: "Map", el: GameMap },
  planner: { label: "Planner", el: PlannerScreen },
  courseSetup: { label: "Add Course", el: CourseSetupScreen },
  graph: { label: "Skill Tree", el: GraphView },
  quiz: { label: "Daily Quiz", el: QuizScreen },
  interview: { label: "Interview", el: InterviewScreen },
  tutor: { label: "Tutor", el: TutorScreen },
} as const;
export type ScreenId = keyof typeof SCREENS;
const MORE_SCREENS: ScreenId[] = ["courseSetup", "planner", "graph", "interview", "quiz", "tutor"];
const TOUR_KEY = "einstein-guided-tour-v1";

function tourCompleted() {
  try { return localStorage.getItem(TOUR_KEY) === "done"; } catch { return false; }
}

export default function App() {
  const [screen, setScreen] = useState<ScreenId>("map");
  const [params, setParams] = useState<ScreenParams>({});
  const navigate = useCallback((s: ScreenId, p: ScreenParams = {}) => { setParams(p); setScreen(s); }, []);
  const [llm, setLlm] = useState<boolean | null>(null);
  const [nextItem, setNextItem] = useState<PlanItem | null>(null);
  const [hasCharacter, setHasCharacter] = useState<boolean | null>(null);
  const [tourOpen, setTourOpen] = useState(() => !tourCompleted());
  const [tourRun, setTourRun] = useState(0);
  const appRef = useRef<HTMLDivElement>(null);
  useEffect(() => { api.health().then((h) => setLlm(h.llm)).catch(() => setLlm(null)); }, []);
  useEffect(() => {
    let active = true;
    rpgApi.profile().then((p) => { if (active) setHasCharacter(!!p.character); })
      .catch(() => { if (active) setHasCharacter(false); });
    return () => { active = false; };
  }, []);
  useEffect(() => {
    let active = true;
    planApi.plan().then((p) => {
      if (active) setNextItem(p.days.find((d) => d.date === p.today)?.items[0] ?? null);
    }).catch(() => { if (active) setNextItem(null); });
    return () => { active = false; };
  }, [screen]);
  useLayoutEffect(() => {
    if (appRef.current) appRef.current.inert = tourOpen;
    const previousOverflow = document.body.style.overflow;
    if (tourOpen) document.body.style.overflow = "hidden";
    return () => { document.body.style.overflow = previousOverflow; };
  }, [tourOpen]);

  const startTour = () => { navigate("map"); setTourRun((n) => n + 1); setTourOpen(true); };
  const finishTour = () => {
    try { localStorage.setItem(TOUR_KEY, "done"); } catch { /* tour still works for this session */ }
    setTourOpen(false);
    navigate("map");
  };
  const goToNextStep = async () => {
    try {
      const p = await planApi.plan();
      const item = p.days.find((d) => d.date === p.today)?.items[0] ?? null;
      setNextItem(item);
      if (!item) { navigate("planner"); return; }
      if (item.kind === "review") navigate("quiz");
      else if (item.kind === "learn") navigate("interview", { conceptId: item.concept_id ?? undefined });
      else navigate("tutor", { assignmentId: item.assignment_id ?? undefined });
    } catch { navigate("planner"); }
  };
  const Screen = SCREENS[screen].el;
  return (
    <div className="app-shell">
      <div className="app" ref={appRef}>
        <Brand />
        <nav className="tabs app-nav" aria-label="Main navigation" data-tour="main-navigation">
          <button className={screen === "map" ? "" : "ghost"} onClick={() => navigate("map")}>Map</button>
          <button className={screen === "path" ? "" : "ghost"} onClick={() => navigate("path")}>Path</button>
          <button className="next-step-button" data-tour="next-step" onClick={goToNextStep}>
            <span>Next step</span>
            <small>{nextItem?.title ?? "View today's plan"}</small>
          </button>
          <select aria-label="More tools" data-tour="more-tools"
            value={MORE_SCREENS.includes(screen) ? screen : ""}
            onChange={(e) => { if (e.target.value) navigate(e.target.value as ScreenId); }}>
            <option value="">More tools…</option>
            {MORE_SCREENS.map((id) => <option key={id} value={id}>{SCREENS[id].label}</option>)}
          </select>
          <button className="ghost tour-replay" onClick={startTour}>Einstein tour</button>
          <span className={`muted llm-status${llm ? " on" : ""}`}>
            {llm === null ? "backend offline" : llm ? "LLM on" : "LLM off (mock mode)"}
          </span>
        </nav>
        {/* key: re-mount on every navigation so screens pick up new params */}
        <div data-tour-screen={screen}>
          <Screen key={`${screen}:${JSON.stringify(params)}`} navigate={navigate} params={params} />
        </div>
        <AgentPanel screen={screen} params={params} />
      </div>
      {tourOpen && <EinsteinTour key={tourRun} screen={screen} hasCharacter={hasCharacter}
        navigate={navigate} onFinish={finishTour} />}
    </div>
  );
}

// Joint: only register screens here. Screens live in knowledge/ (A) and learning/ (B).
import { useEffect, useState } from "react";
import { api } from "./shared/api";
import type { ScreenParams } from "./shared/screen";
import GraphView from "./knowledge/GraphView";
import GameMap from "./learning/GameMap";
import QuizScreen from "./learning/QuizScreen";
import InterviewScreen from "./learning/InterviewScreen";
import TutorScreen from "./learning/TutorScreen";
import PlannerScreen from "./learning/PlannerScreen";

const SCREENS = {
  map: { label: "Map", el: GameMap },
  planner: { label: "Planner", el: PlannerScreen },
  graph: { label: "Skill Tree", el: GraphView },
  quiz: { label: "Daily Quiz", el: QuizScreen },
  interview: { label: "Interview", el: InterviewScreen },
  tutor: { label: "Tutor", el: TutorScreen },
} as const;
export type ScreenId = keyof typeof SCREENS;

export default function App() {
  const [screen, setScreen] = useState<ScreenId>("map");
  const [params, setParams] = useState<ScreenParams>({});
  const navigate = (s: ScreenId, p: ScreenParams = {}) => { setParams(p); setScreen(s); };
  const [llm, setLlm] = useState<boolean | null>(null);
  useEffect(() => { api.health().then((h) => setLlm(h.llm)).catch(() => setLlm(null)); }, []);
  const Screen = SCREENS[screen].el;
  return (
    <div className="app">
      <h1>EinsteinML</h1>
      <nav className="tabs">
        {(Object.keys(SCREENS) as ScreenId[]).map((id) => (
          <button key={id} className={id === screen ? "" : "ghost"} onClick={() => navigate(id)}>
            {SCREENS[id].label}
          </button>
        ))}
        <span className="muted" style={{ marginLeft: "auto", alignSelf: "center" }}>
          {llm === null ? "backend offline" : llm ? "LLM on" : "LLM off (mock mode)"}
        </span>
      </nav>
      {/* key: re-mount on every navigation so screens pick up new params */}
      <Screen key={`${screen}:${JSON.stringify(params)}`} navigate={navigate} params={params} />
    </div>
  );
}

import { useEffect, useMemo, useRef, useState } from "react";
import type { ScreenId } from "../App";
import type { ScreenProps } from "../shared/screen";
import { Sprite, grandmasterGrid, grandmasterPalette } from "./sprites";
import "./game.css";

interface Props {
  screen: ScreenId;
  hasCharacter: boolean | null;
  navigate: ScreenProps["navigate"];
  onFinish: () => void;
}
interface Step { screen: ScreenId; target: string; title: string; text: string }
interface Rect { top: number; left: number; width: number; height: number }

function stepsFor(hasCharacter: boolean | null): Step[] {
  return [
    { screen: "map", target: "#app-title", title: "Welcome to your learning realm", text: "I'm Einstein. I'll guide you through the few steps that matter, then point you to what to do next." },
    { screen: "map", target: hasCharacter ? ".world" : ".hero-create", title: hasCharacter ? "Your learning map" : "Start with your learning profile", text: hasCharacter
      ? "Your concepts become places on this map. Gaps turn into quests, and learning concepts earns progress."
      : "After our tour, answer a couple of questions about your AI experience and what you want to build. I'll use that to suggest a track and adapt my explanations." },
    { screen: "map", target: "[data-tour='next-step']", title: "Follow one clear next step", text: "I'll bring today's planned task here: a quiz, an interview, or assignment help. You can follow the path without deciding which tool to open." },
    { screen: "planner", target: ".daily-goal", title: "Set a pace that fits", text: "The Planner keeps daily study within your time goal, spaces out new concepts, and leaves room before deadlines." },
    { screen: "graph", target: ".explorer .summary", title: "See how ideas connect", text: "The Skill Tree shows what you've learned, what is missing, and which concepts depend on each other." },
    { screen: "interview", target: "[data-tour-screen='interview']", title: "Explain it to find gaps", text: "In an interview, explain a concept in your own words. I'll give feedback and add missing prerequisites to your quests. You can type or use voice." },
    { screen: "quiz", target: "[data-tour-screen='quiz']", title: "Keep knowledge fresh", text: "Daily quizzes bring concepts back just before they fade. Review a card to build lasting mastery." },
    { screen: "tutor", target: "[data-tour-screen='tutor']", title: "Get help when you're stuck", text: "The Tutor works through assignments with hints and questions. More tools has Interview, Quiz, Skill Tree, Planner, and Add Course." },
  ];
}

export default function EinsteinTour({ screen, hasCharacter, navigate, onFinish }: Props) {
  const steps = useMemo(() => stepsFor(hasCharacter), [hasCharacter]);
  const [index, setIndex] = useState(0);
  const [rect, setRect] = useState<Rect | null>(null);
  const nextRef = useRef<HTMLButtonElement>(null);
  const step = steps[index];

  useEffect(() => {
    if (screen !== step.screen) { navigate(step.screen); return; }
    let cancelled = false;
    let timer = 0;
    let target: Element | null = null;
    let tries = 0;
    const measure = () => {
      if (!target || cancelled) return;
      const bounds = target.getBoundingClientRect();
      const pad = 8;
      const left = Math.max(8, bounds.left - pad);
      const top = Math.max(8, bounds.top - pad);
      const right = Math.min(window.innerWidth - 8, bounds.right + pad);
      const bottom = Math.min(window.innerHeight - 8, bounds.bottom + pad);
      setRect({ top, left, width: Math.max(0, right - left), height: Math.max(0, bottom - top) });
    };
    const locate = () => {
      if (cancelled) return;
      target = document.querySelector(step.target);
      if (!target && tries++ < 30) { timer = window.setTimeout(locate, 100); return; }
      target ??= document.querySelector("#app-title");
      if (!target) return;
      target.scrollIntoView({ block: "nearest", behavior: "smooth" });
      timer = window.setTimeout(measure, 220);
      window.addEventListener("resize", measure);
      window.addEventListener("scroll", measure, true);
    };
    setRect(null);
    locate();
    nextRef.current?.focus();
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
      window.removeEventListener("resize", measure);
      window.removeEventListener("scroll", measure, true);
    };
  }, [navigate, screen, step]);

  const move = (to: number) => {
    const next = Math.max(0, Math.min(steps.length - 1, to));
    setIndex(next);
    if (steps[next].screen !== screen) navigate(steps[next].screen);
  };
  const vw = window.innerWidth;
  const vh = window.innerHeight;
  const safeRect = rect ?? { top: 0, left: 0, width: vw, height: vh };
  const right = safeRect.left + safeRect.width;
  const bottom = safeRect.top + safeRect.height;
  const shades = [
    { top: 0, left: 0, width: vw, height: safeRect.top },
    { top: safeRect.top, left: 0, width: safeRect.left, height: safeRect.height },
    { top: safeRect.top, left: right, width: Math.max(0, vw - right), height: safeRect.height },
    { top: bottom, left: 0, width: vw, height: Math.max(0, vh - bottom) },
  ];

  return (
    <div className="einstein-tour" role="presentation" onKeyDownCapture={(e) => e.stopPropagation()}>
      {shades.map((shade, i) => <div key={i} className="tour-shade" style={shade} />)}
      <div className="tour-lock" style={safeRect} />
      {rect && <div className="tour-spotlight" style={safeRect} />}
      <section className="tour-card" role="dialog" aria-modal="true" aria-labelledby="tour-title" aria-describedby="tour-text">
        <div className="tour-portrait"><Sprite grid={grandmasterGrid} palette={grandmasterPalette("wise")} size={104} /></div>
        <div className="tour-copy">
          <div className="tour-progress">EINSTEIN'S TOUR · {index + 1} / {steps.length}</div>
          <h2 id="tour-title">{step.title}</h2>
          <p id="tour-text">{step.text}</p>
          <div className="tour-controls">
            <button className="ghost" disabled={index === 0} onClick={() => move(index - 1)}>Back</button>
            <button ref={nextRef} onClick={() => index === steps.length - 1 ? onFinish() : move(index + 1)}>
              {index === steps.length - 1 ? "Finish tour" : "Next"}
            </button>
          </div>
        </div>
      </section>
    </div>
  );
}

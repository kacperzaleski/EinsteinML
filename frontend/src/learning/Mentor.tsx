// Owner: B. Grandmaster Gradien's RPG dialog box. Pops up when he has something new to say on this
// screen (or reacts to an event); otherwise he waits, minimized, in the corner: click him to ask.
import { useEffect, useRef, useState } from "react";
import type { ScreenId } from "../App";
import type { ScreenProps } from "../shared/screen";
import { askMentor, type MentorEvent, type MentorLine } from "./mentor";
import { Sprite, grandmasterGrid, grandmasterPalette } from "./sprites";
import "./game.css";

interface Props {
  screen: string;
  navigate: ScreenProps["navigate"];
  event?: MentorEvent | null; // a new event object = a new reaction
}

export default function Mentor({ screen, navigate, event }: Props) {
  const [name, setName] = useState("Grandmaster Gradien");
  const [queue, setQueue] = useState<MentorLine[]>([]);
  const [idx, setIdx] = useState(0);
  const [open, setOpen] = useState(false);
  const [shown, setShown] = useState(0); // typewriter: characters revealed
  const timer = useRef<number | undefined>(undefined);

  const show = (lines: MentorLine[]) => {
    if (!lines.length) return; // nothing new: stay quiet
    setQueue(lines); setIdx(0); setShown(0); setOpen(true);
  };
  const ask = (extra: { event?: MentorEvent; ask?: boolean } = {}) =>
    askMentor(screen, extra).then((r) => { setName(r.name); show(r.lines); }).catch(() => {});

  useEffect(() => { ask(event ? { event } : {}); }, [screen, event]); // eslint-disable-line react-hooks/exhaustive-deps

  const line = queue[idx];
  useEffect(() => {
    if (!open || !line) return;
    window.clearInterval(timer.current);
    timer.current = window.setInterval(() => setShown((n) => (n >= line.text.length ? n : n + 2)), 18);
    return () => window.clearInterval(timer.current);
  }, [open, line]);

  if (!open || !line) {
    return (
      <button className="mentor-mini" title={`Ask ${name}`} onClick={() => ask({ ask: true })}>
        <Sprite grid={grandmasterGrid} palette={grandmasterPalette("idle")} size={48} />
      </button>
    );
  }

  const typing = shown < line.text.length;
  const next = () => {
    if (typing) { setShown(line.text.length); return; }
    if (idx + 1 < queue.length) { setIdx(idx + 1); setShown(0); } else setOpen(false);
  };

  return (
    <div className="mentor">
      <div className="mentor-portrait bob-slow">
        <Sprite grid={grandmasterGrid} palette={grandmasterPalette(line.mood)} size={96} />
      </div>
      <div className="mentor-box" onClick={next}>
        <div className="mentor-name">{name}</div>
        <p>{line.text.slice(0, shown)}{typing && <span className="caret">▌</span>}</p>
        {!typing && line.actions.length > 0 && (
          <div className="mentor-actions">
            {line.actions.map((a) => (
              <button key={a.label} onClick={(e) => {
                e.stopPropagation(); setOpen(false);
                navigate(a.screen as ScreenId, { conceptId: a.concept_id ?? undefined, assignmentId: a.assignment_id ?? undefined });
              }}>{a.label}</button>
            ))}
          </div>
        )}
        <div className="mentor-foot muted">
          {queue.length > 1 && `${idx + 1}/${queue.length} · `}{typing ? "click to skip" : idx + 1 < queue.length ? "▶ next" : "▶ close"}
          <button className="ghost mentor-x" onClick={(e) => { e.stopPropagation(); setOpen(false); }}>×</button>
        </div>
      </div>
    </div>
  );
}
